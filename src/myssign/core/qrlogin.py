"""米游社扫码登录。

主流程（v2 时代，默认）：**passport 网页扫码**

1. POST passport-api.miyoushe.com/account/ma-cn-passport/web/createQRLogin
   （请求头：x-rpc-app_id=bll8iq97cem8、x-rpc-device_id）
   → data.url（二维码内容）、data.ticket
2. 用户在米游社 App「扫一扫」→ 打开确认页 → 确认登录
3. 轮询 POST .../web/queryQRLoginStatus {"ticket"}
   → data.status: Created / Scanned / Confirmed；-3501 过期、-3505 取消
   确认后从**响应头 Set-Cookie** 取得登录凭证：
   Account ID、MiHoYo ID、LToken(V2)、Cookie Token
4. 将 Set-Cookie 拼成完整 Cookie 落盘（无需 game_token 转换链）

兼容流程（legacy）：hk4e-sdk panda 扫码 + GameToken → SToken → CookieToken
转换链（仅旧版 v1 令牌可用；新账号返回 v2 令牌时会失败，默认不启用）。

接口参考：UIGF-org/mihoyo-api-collect「米游社扫码登录」、
starudream/miyoushe-task。
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from . import ds
from .client import MiyoClient, data_of, is_ok, message, retcode

# 新版 passport 网页扫码
PASSPORT_HOST = "https://passport-api.miyoushe.com"
CREATE_QR = f"{PASSPORT_HOST}/account/ma-cn-passport/web/createQRLogin"
QUERY_QR = f"{PASSPORT_HOST}/account/ma-cn-passport/web/queryQRLoginStatus"

# 旧版 panda 扫码（v1 令牌）
FETCH_URL = "https://hk4e-sdk.mihoyo.com/hk4e_cn/combo/panda/qrcode/fetch"
QUERY_URL = "https://hk4e-sdk.mihoyo.com/hk4e_cn/combo/panda/qrcode/query"
GTOKEN_URL = "https://api-takumi.mihoyo.com/account/ma-cn-session/app/getTokenByGameToken"
CTOKEN_URL = "https://api-takumi.mihoyo.com/auth/api/getCookieAccountInfoBySToken"
LTOKEN_URL = "https://passport-api.mihoyo.com/account/auth/api/getLTokenBySToken"

APP_VERSION = "2.81.1"
APP_ID = "bll8iq97cem8"

_WEB_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://user.mihoyo.com/",
    "Content-Type": "application/json",
}

_APP_BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 13; 22011211C Build/TP1A.220624.014; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/104.0.5112.97 "
        f"Mobile Safari/537.36 miHoYoBBS/{APP_VERSION}"
    ),
    "Referer": "https://app.mihoyo.com",
    "x-rpc-app_version": APP_VERSION,
    "x-rpc-app_id": APP_ID,
    "x-rpc-verify_key": APP_ID,
    "x-rpc-client_type": "2",
    "x-rpc-device_name": "Xiaomi 22011211C",
    "x-rpc-device_model": "22011211C",
    "x-rpc-sys_version": "13",
    "x-rpc-channel": "miyousheluodi",
    "Content-Type": "application/json",
}

# 需要脱敏的键（令牌/账号标识）
_SENSITIVE_KEYS = ("token", "stoken", "cookie_token", "ltoken", "game_token",
                   "ticket", "mid", "uid", "account_id")

# 构建登录 Cookie 时保留的字段（v1/v2 全兼容）
_COOKIE_KEEP = (
    "account_id", "account_id_v2", "cookie_token", "cookie_token_v2",
    "ltoken", "ltoken_v2", "ltuid", "ltuid_v2", "ltmid_v2",
    "stoken", "stoken_v2", "stuid", "stuid_v2", "mid",
    "login_ticket", "login_uid",
)


def sanitize(obj: Any) -> Any:
    """递归脱敏：令牌类字段只保留首尾片段，避免写入日志泄露凭证。"""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            key = str(k).lower()
            if any(s in key for s in _SENSITIVE_KEYS) and isinstance(v, str) \
                    and len(v) > 12:
                out[k] = f"{v[:6]}…{v[-4:]}"
            else:
                out[k] = sanitize(v)
        return out
    if isinstance(obj, list):
        return [sanitize(x) for x in obj]
    return obj


class QrLoginError(Exception):
    """扫码登录流程错误（网络 / 接口返回异常）。"""


class QrLogin:
    """一次扫码登录会话。

    mode="web"（默认）：passport 网页扫码，确认后从 Set-Cookie 取凭证。
    mode="legacy"：panda 扫码 + GameToken 转换链（v1 令牌）。
    """

    def __init__(self, client: MiyoClient, app_id: str = "8",
                 device_id: Optional[str] = None, log=None, mode: str = "web"):
        self.client = client
        self.app_id = app_id
        self.device_id = device_id or uuid.uuid4().hex
        self.log = log
        self.mode = mode

    def _info(self, msg: str) -> None:
        if self.log is not None:
            try:
                self.log.info(msg)
            except Exception:
                pass

    def _trace(self, step: str, resp: Dict[str, Any]) -> None:
        self._info(f"[扫码登录] {step}: retcode={retcode(resp)} "
                   f"message={message(resp)} data={sanitize(data_of(resp))}")

    # ------------------------------------------------------------------
    def _web_headers(self) -> Dict[str, str]:
        h = dict(_WEB_HEADERS)
        h["x-rpc-app_id"] = APP_ID
        h["x-rpc-device_id"] = self.device_id
        h["x-rpc-client_type"] = "4"
        return h

    def _app_headers(self, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        h = dict(_APP_BASE_HEADERS)
        h["x-rpc-device_id"] = self.device_id
        h["DS"] = ds.ds_app_qvu()
        if extra:
            h.update(extra)
        return h

    # ------------------------------------------------------------------
    def create(self) -> Tuple[str, str]:
        """生成二维码。返回 (二维码内容URL, ticket)。"""
        if self.mode == "web":
            resp = self.client.post(
                CREATE_QR, json_body={}, headers=self._web_headers(),
                allow_retry=False)
            self._trace("生成二维码(passport)", resp)
            data = data_of(resp) or {}
            url, ticket = str(data.get("url", "")), str(data.get("ticket", ""))
            if retcode(resp) != 0 or not url:
                raise QrLoginError(
                    f"生成二维码失败: retcode={retcode(resp)} {message(resp)} "
                    f"完整响应={sanitize(resp)}")
            if not ticket:
                ticket = (parse_qs(urlparse(url).query).get("tk") or [""])[0]
            if not ticket:
                raise QrLoginError(f"二维码响应中缺少 ticket 参数: {url}")
            return url, ticket
        # legacy: panda
        resp = self.client.post(
            FETCH_URL,
            json_body={"app_id": self.app_id, "device": self.device_id},
            headers=self._app_headers(), allow_retry=False)
        self._trace("生成二维码(panda)", resp)
        data = data_of(resp) or {}
        url = str(data.get("url", ""))
        if retcode(resp) != 0 or not url:
            raise QrLoginError(
                f"生成二维码失败: retcode={retcode(resp)} {message(resp)} "
                f"完整响应={sanitize(resp)}")
        ticket = (parse_qs(urlparse(url).query).get("ticket") or [""])[0]
        if not ticket:
            raise QrLoginError(f"二维码 URL 中缺少 ticket 参数: {url}")
        return url, ticket

    def query(self, ticket: str) -> Dict[str, Any]:
        """查询扫码状态。

        web 模式返回 {"stat": "Init"|"Scanned"|"Confirmed"|"Expired",
                      "raw": None, "cookies": {name: value} 当 Confirmed}
        legacy 模式返回 {"stat", "raw": {uid, token}, "cookies": None}
        """
        if self.mode == "web":
            resp, resp_cookies = self.client.request_raw(
                "POST", QUERY_QR, json_body={"ticket": ticket},
                headers=self._web_headers(), allow_retry=False)
            rc = retcode(resp)
            if rc in (-3501, -3505):
                return {"stat": "Expired", "raw": None, "cookies": None}
            self._trace("轮询扫码状态(passport)", resp)
            if rc != 0:
                raise QrLoginError(
                    f"查询扫码状态失败: retcode={rc} {message(resp)} "
                    f"完整响应={sanitize(resp)}")
            data = data_of(resp) or {}
            status = str(data.get("status", "Created"))
            stat_map = {"Created": "Init", "Scanned": "Scanned",
                        "Confirmed": "Confirmed"}
            stat = stat_map.get(status, status)
            if stat == "Confirmed" and resp_cookies:
                self._info("[扫码登录] 收到 Set-Cookie: "
                           + ", ".join(sorted(resp_cookies.keys())))
            return {"stat": stat, "raw": None,
                    "cookies": resp_cookies if stat == "Confirmed" else None}

        # legacy: panda
        resp = self.client.post(
            QUERY_URL,
            json_body={"app_id": self.app_id, "device": self.device_id,
                       "ticket": ticket},
            headers=self._app_headers(), allow_retry=False)
        self._trace("轮询扫码状态(panda)", resp)
        if retcode(resp) == -106:
            return {"stat": "Expired", "raw": None, "cookies": None}
        data = data_of(resp) or {}
        stat = str(data.get("stat", "Init"))
        payload = data.get("payload") or {}
        raw: Optional[Dict[str, Any]] = None
        raw_str = payload.get("raw", "")
        if stat == "Confirmed" and raw_str:
            try:
                raw = json.loads(raw_str)
            except ValueError:
                raw = None
        if stat == "Confirmed" and not raw and payload.get("ext"):
            try:
                ext = json.loads(payload["ext"])
                if isinstance(ext, dict):
                    raw = ext
            except ValueError:
                raw = None
        if raw and not (raw.get("uid") and raw.get("token")):
            token = raw.get("token") or raw.get("game_token") or ""
            uid = (raw.get("uid") or raw.get("account_id") or raw.get("aid")
                   or raw.get("mid") or "")
            if token and uid:
                raw = {"uid": str(uid), "token": str(token)}
            else:
                raw = None
        if retcode(resp) != 0 and stat != "Expired":
            raise QrLoginError(
                f"查询扫码状态失败: retcode={retcode(resp)} {message(resp)} "
                f"完整响应={sanitize(resp)}")
        return {"stat": stat, "raw": raw, "cookies": None}

    # ------------------------------------------------------------------
    @staticmethod
    def build_web_cookie(cookies: Dict[str, str]) -> str:
        """把 Set-Cookie 字典拼成登录 Cookie 字符串（v1/v2 全兼容）。"""
        parts = []
        for k, v in sorted(cookies.items()):
            if k in _COOKIE_KEEP and v:
                parts.append(f"{k}={v}")
        # 兜底：Set-Cookie 名字不在白名单但明显是凭证字段也保留
        for k, v in sorted(cookies.items()):
            if k not in _COOKIE_KEEP and ("token" in k or "uid" in k or "mid" in k):
                parts.append(f"{k}={v}")
        if not parts:
            raise QrLoginError(f"响应 Cookie 中没有可用登录字段: {list(cookies.keys())}")
        return "; ".join(parts)

    def convert(self, uid: str, game_token: str) -> str:
        """legacy: GameToken → 完整 Cookie（v1 令牌）。"""
        resp = self.client.post(
            GTOKEN_URL,
            json_body={"account_id": int(uid), "game_token": game_token},
            headers=self._app_headers(), allow_retry=False)
        self._trace("GameToken换SToken", resp)
        if retcode(resp) != 0:
            raise QrLoginError(
                f"获取 SToken 失败: retcode={retcode(resp)} {message(resp)} "
                f"完整响应={sanitize(resp)}")
        data = data_of(resp) or {}
        token = (data.get("token") or {}).get("token", "")
        user_info = data.get("user_info") or {}
        mid = str(user_info.get("mid", ""))
        if not token:
            raise QrLoginError(f"接口未返回 SToken: {sanitize(resp)}")

        stoken_cookie = f"stuid={uid};stoken={token}"
        if mid:
            stoken_cookie = f"stuid={uid};mid={mid};stoken={token}"

        resp2 = self.client.get(
            CTOKEN_URL,
            params={"stoken": token, "uid": uid},
            headers=self._app_headers(),
            cookies={"Cookie": stoken_cookie},
            allow_retry=False)
        self._trace("SToken换CookieToken", resp2)
        if retcode(resp2) != 0:
            raise QrLoginError(
                f"获取 CookieToken 失败: retcode={retcode(resp2)} {message(resp2)} "
                f"完整响应={sanitize(resp2)}")
        cookie_token = ((data_of(resp2) or {}).get("cookie_token") or "").strip()
        if not cookie_token:
            raise QrLoginError(f"接口未返回 cookie_token: {sanitize(resp2)}")

        ltoken = ""
        try:
            resp3 = self.client.get(
                LTOKEN_URL,
                params={"stoken": token, "uid": uid},
                headers=self._app_headers(),
                cookies={"Cookie": stoken_cookie},
                allow_retry=False)
            self._trace("SToken换LToken", resp3)
            if retcode(resp3) == 0:
                ltoken = ((data_of(resp3) or {}).get("ltoken") or "").strip()
        except Exception as e:  # noqa: BLE001
            self._info(f"[扫码登录] 获取 LToken 失败（不致命）: {e!r}")

        parts = [f"account_id={uid}", f"cookie_token={cookie_token}"]
        if ltoken:
            parts += [f"ltoken={ltoken}", f"ltuid={uid}"]
        parts += [f"stoken={token}", f"stuid={uid}"]
        if mid:
            parts.append(f"mid={mid}")
        return "; ".join(parts)
