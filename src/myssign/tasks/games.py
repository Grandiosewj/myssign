"""游戏每日签到任务（原神 / 星穹铁道 / 崩坏3 / 未定事件簿 / 绝区零）。

流程（每个启用的游戏）：
1. 用 Cookie 调用绑定接口拿到该游戏的 UID 与区服；
2. 查询签到信息（是否已签、累计天数、今日奖励）；
3. 未签到则调用签到接口（完整风控头 + 兜底极简头两套策略）；
4. 汇总结果。

接口与 act_id 参考（2025 年仍在维护的开源实现）：
- gsuid_core   : https://github.com/Genshin-bots/gsuid_core
- AutoLiver    : https://github.com/tuotuooo/AutoLiver
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Optional

from ..core import ds
from ..core.client import (ClientError, MiyoClient, TaskCancelled, data_of,
                           is_ok, message, retcode)
from ..core.config import Config
from ..core.device import UA_WEB_MYS, ensure_device
from ..core.logger import AppLogger
from .base import BaseTask, TaskResult

# 风控"死码"：命中时尝试换极简请求头重试（参考 gsuid_core _DEAD_CODE）
_DEAD_CODES = {10035, 5003, 10041, 1034}

# 已签到（正常跳过，不算错误）
_ALREADY_SIGNED = {-5003}


def resource_path(rel: str) -> str:
    """资源文件路径（兼容 PyInstaller 打包与源码运行）。

    - 打包后资源位于 ``<应用目录>\\_internal\\myssign\\resources\\``；
    - 源码运行时位于 ``src/myssign/resources/``。
    依次探测候选路径，取第一个存在的文件。
    """
    candidates = []
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidates.append(os.path.join(base, "myssign", rel))
        candidates.append(os.path.join(base, rel))
    candidates.append(os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), rel))
    for cand in candidates:
        if os.path.exists(cand):
            return cand
    return candidates[-1]


def load_game_defs() -> Dict[str, Dict[str, Any]]:
    path = resource_path(os.path.join("resources", "games.json"))
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return raw.get("games", raw)


class GameSignTask(BaseTask):
    name = "游戏每日签到"

    def __init__(self, config: Config, client: MiyoClient, log: AppLogger,
                 game_defs: Optional[Dict[str, Dict[str, Any]]] = None):
        super().__init__(config, client, log)
        self.game_defs = game_defs or load_game_defs()

    # ------------------------------------------------------------------
    def _web_headers(self, game: Dict[str, Any], device_id: str, device_fp: str,
                     app_version: str) -> Dict[str, str]:
        h = {
            "User-Agent": UA_WEB_MYS,
            "x-rpc-app_version": app_version,
            "x-rpc-client_type": "5",
            "X-Requested-With": "com.mihoyo.hyperion",
            "Referer": "https://webstatic.mihoyo.com/",
            "Origin": "https://webstatic.mihoyo.com/",
            "Content-Type": "application/json",
            "x-rpc-device_id": device_id,
            "x-rpc-device_fp": device_fp,
            "DS": ds.ds_web_lk2(),
        }
        signgame = game.get("signgame", "")
        if signgame:
            h["x-rpc-signgame"] = signgame
        return h

    @staticmethod
    def _minimal_headers(game: Dict[str, Any]) -> Dict[str, str]:
        """极简请求头（AutoLiver 风格）：仅 Cookie + signgame。"""
        h = {"Content-Type": "application/json"}
        signgame = game.get("signgame", "")
        if signgame:
            h["x-rpc-signgame"] = signgame
        return h

    # ------------------------------------------------------------------
    def get_roles(self, game: Dict[str, Any], cookie: str) -> List[Dict[str, Any]]:
        url = (game["api_base"] + "/binding/api/getUserGameRolesByCookie"
               + f"?game_biz={game['game_biz']}&lang=zh-cn")
        headers = {"User-Agent": UA_WEB_MYS, "Referer": "https://webstatic.mihoyo.com/"}
        resp = self.client.get(url, headers=headers, cookies={"Cookie": cookie})
        if not is_ok(resp):
            raise ClientError(f"获取{game['name']}角色失败: retcode={retcode(resp)} {message(resp)}")
        return (data_of(resp) or {}).get("list", []) or []

    def get_sign_info(self, game: Dict[str, Any], cookie: str, uid: str,
                      region: str) -> Dict[str, Any]:
        params = {"act_id": game["act_id"], "lang": "zh-cn",
                  "region": region, "uid": uid}
        url = game["api_base"] + game.get("info_path", "/event/luna/info")
        headers = {"User-Agent": UA_WEB_MYS, "Referer": "https://webstatic.mihoyo.com/"}
        signgame = game.get("signgame", "")
        if signgame:
            headers["x-rpc-signgame"] = signgame
        resp = self.client.get(url, params=params, headers=headers,
                               cookies={"Cookie": cookie})
        if not is_ok(resp):
            raise ClientError(f"查询{game['name']}签到信息失败: retcode={retcode(resp)} {message(resp)}")
        return (data_of(resp) or {}) if isinstance(data_of(resp), dict) else {}

    def get_rewards(self, game: Dict[str, Any]) -> List[Dict[str, Any]]:
        params = {"act_id": game["act_id"], "lang": "zh-cn"}
        url = game["api_base"] + game.get("home_path", "/event/luna/home")
        resp = self.client.get(url, params=params,
                               headers={"User-Agent": UA_WEB_MYS})
        data = data_of(resp)
        return (data or {}).get("awards", []) if isinstance(data, dict) else []

    def sign(self, game: Dict[str, Any], cookie: str, uid: str, region: str,
             device_id: str, device_fp: str, app_version: str) -> Dict[str, Any]:
        """执行签到。返回最终响应；触发风控时用极简头重试一次。"""
        url = game["api_base"] + game.get("sign_path", "/event/luna/sign")
        body = {"act_id": game["act_id"], "region": region, "uid": uid, "lang": "zh-cn"}
        headers = self._web_headers(game, device_id, device_fp, app_version)
        resp = self.client.post(url, json_body=body, headers=headers,
                                cookies={"Cookie": cookie}, allow_retry=False)
        # 命中风控死码 → 换极简头重试一次（与 AutoLiver 策略对齐）
        if retcode(resp) in _DEAD_CODES:
            self.log.warn(f"{game['name']} 首次请求返回 {retcode(resp)}，"
                          f"改用极简请求头重试…")
            resp = self.client.post(url, json_body=body,
                                    headers=self._minimal_headers(game),
                                    cookies={"Cookie": cookie}, allow_retry=False)
        return resp

    @staticmethod
    def _reward_text(game: Dict[str, Any], total_sign_day: int,
                     rewards: List[Dict[str, Any]]) -> str:
        if not rewards or total_sign_day <= 0:
            return ""
        idx = min(total_sign_day, len(rewards)) - 1
        reward = rewards[idx]
        return f"{reward.get('name', '?')}×{reward.get('cnt', '?')}"

    # ------------------------------------------------------------------
    def run(self, account_name: str, cookie: str) -> List[TaskResult]:
        results: List[TaskResult] = []
        advanced = self.config.advanced()
        app_version = str(advanced.get("app_version", "2.102.1"))
        acc = self.config.find_account(account_name) or {}
        device = ensure_device(acc, self.client)
        device_id, device_fp = device["device_id"], device["device_fp"]

        for key, game in self.game_defs.items():
            if not game.get("enabled", True) or not self.config.games().get(key, True):
                continue
            try:
                roles = self.get_roles(game, cookie)
                if not roles:
                    results.append(TaskResult(f"{game['name']}签到", "skip",
                                              "该账号未绑定此游戏角色"))
                    continue
                for role in roles:
                    uid = str(role.get("game_uid", ""))
                    region = str(role.get("region") or game.get("region", ""))
                    nickname = str(role.get("nickname", uid))
                    task = f"{game['name']}签到 ({nickname})"
                    info = self.get_sign_info(game, cookie, uid, region)
                    is_sign = bool(info.get("is_sign", False))
                    total_day = int(info.get("total_sign_day", 0) or 0)
                    if is_sign:
                        results.append(TaskResult(task, "skip",
                                                  f"今日已签到（累计 {total_day} 天）"))
                        continue
                    resp = self.sign(game, cookie, uid, region, device_id,
                                     device_fp, app_version)
                    rc = retcode(resp)
                    data = data_of(resp)
                    if isinstance(data, dict) and data.get("gt"):
                        results.append(TaskResult(task, "error",
                                                  "触发风控验证码，请先在米游社 App/网页手动完成一次签到"))
                        continue
                    if rc == 0 or rc in _ALREADY_SIGNED:
                        rewards = self.get_rewards(game) if rc == 0 else []
                        new_day = total_day + (1 if rc == 0 else 0)
                        reward = self._reward_text(game, new_day, rewards)
                        detail = f"签到成功，累计 {new_day} 天"
                        if reward:
                            detail += f"，今日奖励：{reward}"
                        results.append(TaskResult(task, "success", detail))
                    else:
                        results.append(TaskResult(task, "error",
                                                  f"签到失败: retcode={rc} {message(resp)}"))
            except TaskCancelled:
                raise
            except ClientError as e:
                results.append(TaskResult(f"{game['name']}签到", "error", str(e)))
            except Exception as e:  # noqa: BLE001 - 任务级兜底
                self.log.error(f"{game['name']}签到异常: {e!r}")
                results.append(TaskResult(f"{game['name']}签到", "error", f"异常: {e!r}"))
        return results
