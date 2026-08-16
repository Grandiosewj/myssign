"""配置管理：%APPDATA%\\MysSign\\config.json + Windows DPAPI 加密存储 Cookie。

安全设计：
- Cookie 是账号凭证，默认使用 Windows DPAPI（CryptProtectData）加密后
  再落盘；DPAPI 密钥由当前 Windows 用户派生，其它用户/其它机器无法解密。
- 若 DPAPI 不可用（极少见），退回 base64 存储并在界面中提示风险。
- 一切数据仅保存在本机，不上传任何第三方服务器。
"""

from __future__ import annotations

import base64
import ctypes
import json
import os
import sys
from ctypes import wintypes
from typing import Any, Dict, List, Optional

APP_DIR_NAME = "MysSign"

DEFAULTS: Dict[str, Any] = {
    "accounts": [],                       # [{"name","cookie","device_id","device_fp","enabled"}]
    "games": {},                          # {"genshin": true, ...}（默认在 games.json 中）
    "bbs_tasks": {
        "enabled": True,
        "sign": True,                     # 米游社打卡 (gids=2 原神区)
        "view": True,                     # 浏览帖子
        "upvote": True,                   # 点赞帖子
        "share": True,                    # 分享帖子
        "gids": "2",
        "forum_id": 26,                   # 任务所用版块（26=原神）
        "view_count": 3,
        "upvote_count": 3,
    },
    "schedule": {
        "enabled": True,
        "daily_time": "07:30",
        "auto_start": False,              # 开机自启（注册表 Run 键）
        "minimize_to_tray": False,        # 启动时最小化到托盘（默认关闭，双击即显示主窗口）
        "close_to_tray": True,
    },
    "advanced": {
        "random_delay": [1, 4],           # 每次请求前随机延迟区间(秒)
        "request_timeout": 15,
        "host_map": {},                   # {"https://host": "http://127.0.0.1:port"} 测试/代理
        "app_version": "2.102.1",
    },
    "ui": {
        "theme": "mys",                   # 主题键，见 myssign/themes.py
        "custom_palette": {},             # 自定义主题调色板（primary/bg/panel/text 等）
    },
    "last_run": {},                       # {"account_name": "YYYY-MM-DD"}
}


def app_data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def config_path() -> str:
    return os.path.join(app_data_dir(), "config.json")


# ---------------------------------------------------------------------------
# DPAPI 加解密（Windows）
# ---------------------------------------------------------------------------
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _make_blob(data: bytes) -> _DATA_BLOB:
    buf = ctypes.create_string_buffer(data, max(len(data), 1))
    return _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))


def dpapi_available() -> bool:
    return sys.platform == "win32"


def dpapi_encrypt(plain: bytes) -> bytes:
    if not dpapi_available():
        raise OSError("DPAPI 仅适用于 Windows")
    inp = _make_blob(plain)
    out = _DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(inp), "MysSign", None, None, None, 0x01, ctypes.byref(out)
    )
    if not ok:
        raise OSError("CryptProtectData 调用失败")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def dpapi_decrypt(blob: bytes) -> bytes:
    if not dpapi_available():
        raise OSError("DPAPI 仅适用于 Windows")
    inp = _make_blob(blob)
    out = _DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(inp), None, None, None, None, 0x01, ctypes.byref(out)
    )
    if not ok:
        raise OSError("CryptUnprotectData 调用失败（可能已更换 Windows 用户）")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _encrypt_cookie(cookie: str) -> str:
    try:
        return "dpapi:" + base64.b64encode(dpapi_encrypt(cookie.encode("utf-8"))).decode("ascii")
    except Exception:
        return "plain:" + base64.b64encode(cookie.encode("utf-8")).decode("ascii")


def _decrypt_cookie(stored: str) -> str:
    if stored.startswith("dpapi:"):
        return dpapi_decrypt(base64.b64decode(stored[len("dpapi:"):])).decode("utf-8")
    if stored.startswith("plain:"):
        return base64.b64decode(stored[len("plain:"):]).decode("utf-8")
    return stored


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
class Config:
    def __init__(self, path: Optional[str] = None):
        self.path = path or config_path()
        self.data: Dict[str, Any] = json.loads(json.dumps(DEFAULTS))
        self.load()

    # -- 读写 ------------------------------------------------------------
    def load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                merged = json.loads(json.dumps(DEFAULTS))
                self._deep_merge(merged, saved)
                self.data = merged
            except Exception:
                pass

    @staticmethod
    def _deep_merge(base: Dict, override: Dict) -> None:
        for k, v in override.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                Config._deep_merge(base[k], v)
            else:
                base[k] = v

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # -- 账号 ------------------------------------------------------------
    @property
    def accounts(self) -> List[Dict[str, Any]]:
        return self.data.setdefault("accounts", [])

    def find_account(self, name: str) -> Optional[Dict[str, Any]]:
        for acc in self.accounts:
            if acc.get("name") == name:
                return acc
        return None

    def account_names(self) -> List[str]:
        return [a.get("name", "") for a in self.accounts if a.get("name")]

    def get_cookie(self, name: str) -> str:
        acc = self.find_account(name)
        if not acc:
            raise KeyError(f"账号不存在: {name}")
        return _decrypt_cookie(acc.get("cookie", ""))

    def add_or_update_account(self, name: str, cookie: str, enabled: bool = True) -> None:
        stored = _encrypt_cookie(cookie)
        acc = self.find_account(name)
        if acc:
            acc["cookie"] = stored
            acc["enabled"] = enabled
        else:
            self.accounts.append({
                "name": name,
                "cookie": stored,
                "device_id": "",
                "device_fp": "",
                "enabled": enabled,
            })
        self.save()

    def remove_account(self, name: str) -> None:
        self.data["accounts"] = [a for a in self.accounts if a.get("name") != name]
        self.save()

    def rename_account(self, old_name: str, new_name: str) -> None:
        """账号重命名（原地修改，保留凭证/设备信息）。"""
        new_name = new_name.strip()
        if old_name == new_name:
            return
        if self.find_account(new_name):
            raise ValueError(f"账号「{new_name}」已存在，请换一个名称")
        acc = self.find_account(old_name)
        if not acc:
            raise KeyError(f"账号不存在: {old_name}")
        acc["name"] = new_name
        # last_run 记录随账号名迁移
        last_run = self.data.get("last_run", {})
        if old_name in last_run:
            last_run[new_name] = last_run.pop(old_name)
        self.save()

    # -- 便捷访问 ----------------------------------------------------------
    def games(self) -> Dict[str, Any]:
        return self.data.setdefault("games", {})

    def bbs_tasks(self) -> Dict[str, Any]:
        return self.data.setdefault("bbs_tasks", {})

    def schedule(self) -> Dict[str, Any]:
        return self.data.setdefault("schedule", {})

    def advanced(self) -> Dict[str, Any]:
        return self.data.setdefault("advanced", {})

    def ui(self) -> Dict[str, Any]:
        return self.data.setdefault("ui", {})

    def last_run(self, account: str) -> str:
        return str(self.data.setdefault("last_run", {}).get(account, ""))

    def set_last_run(self, account: str, day: str) -> None:
        self.data.setdefault("last_run", {})[account] = day
        self.save()
