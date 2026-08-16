"""运行器：账号校验、Cookie 续期与全部任务的编排入口（GUI / CLI 共用）。"""

from __future__ import annotations

import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from .core.client import (ClientError, MiyoClient, TaskCancelled, data_of,
                          is_ok, message, retcode)
from .core.config import Config
from .core.cookie import build_web_cookie, has_valid_login, parse_cookie
from .core.device import UA_WEB_MYS
from .core.logger import AppLogger
from .tasks.activity import ActivityTask
from .tasks.base import TaskResult
from .tasks.bbs import BbsTask
from .tasks.games import GameSignTask


class Runner:
    def __init__(self, config: Config, log: AppLogger,
                 progress_cb: Optional[Callable[[str], None]] = None,
                 cancel_event=None):
        self.config = config
        self.log = log
        self.progress_cb = progress_cb
        self.cancel_event = cancel_event

    def _check_cancelled(self) -> None:
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise TaskCancelled("任务已被用户终止")

    def build_client(self) -> MiyoClient:
        adv = self.config.advanced()
        delay = tuple(int(x) for x in adv.get("random_delay", [1, 4]))
        return MiyoClient(
            timeout=int(adv.get("request_timeout", 15)),
            host_map=adv.get("host_map", {}) or {},
            delay_range=delay,
            log=self.log.info,
            cancel_event=self.cancel_event,
        )

    # ------------------------------------------------------------------
    @staticmethod
    def try_refresh_cookie_token(client: MiyoClient, cookie: str) -> Optional[str]:
        """Cookie 缺 cookie_token 但有 stoken 时，自动换发 cookie_token。"""
        d = parse_cookie(cookie)
        if "cookie_token" in d or "cookie_token_v2" in d:
            return cookie
        stoken = d.get("stoken") or d.get("stoken_v2")
        uid = d.get("stuid") or d.get("stuid_v2") or d.get("account_id")
        if not stoken or not uid:
            return None
        resp = client.get(
            "https://passport-api.mihoyo.com/account/auth/api/getCookieAccountInfoBySToken",
            params={"stoken": stoken, "uid": uid},
            headers={"Cookie": f"stuid={uid};stoken={stoken}",
                     "User-Agent": UA_WEB_MYS},
        )
        data = data_of(resp)
        if retcode(resp) != 0 or not isinstance(data, dict) or not data.get("cookie_token"):
            return None
        extra = {k: v for k, v in d.items() if k not in ("cookie_token", "stoken")}
        new_d = {"account_id": uid, "cookie_token": str(data["cookie_token"])}
        new_d.update(extra)
        return "; ".join(f"{k}={v}" for k, v in new_d.items())

    def validate_cookie(self, cookie: str) -> Tuple[bool, str, str]:
        """校验 Cookie 是否可用。

        返回 (ok, nickname, message)。校验时自动尝试 stoken 换证。
        """
        if not has_valid_login(cookie):
            return False, "", "Cookie 缺少登录字段（需要 cookie_token 或 stoken）"
        client = self.build_client()
        refreshed = self.try_refresh_cookie_token(client, cookie)
        use = refreshed or cookie
        try:
            resp = client.get(
                "https://api-takumi.mihoyo.com/binding/api/getUserGameRolesByCookie"
                "?game_biz=hk4e_cn&lang=zh-cn",
                headers={"User-Agent": UA_WEB_MYS,
                         "Referer": "https://webstatic.mihoyo.com/"},
                cookies={"Cookie": use},
            )
        except ClientError as e:
            return False, "", f"网络错误: {e}"
        rc = retcode(resp)
        if rc == 0:
            roles = (data_of(resp) or {}).get("list", []) or []
            nickname = str(roles[0].get("nickname", "")) if roles else ""
            note = ("（已自动用 stoken 换发 cookie_token）"
                    if refreshed and refreshed != cookie else "")
            return True, nickname, f"校验通过{note}"
        if rc in (-100, 10001):
            return False, "", f"Cookie 已失效或被风控拦截 ({message(resp, '请重新登录米游社后复制 Cookie')})"
        return False, "", f"校验失败: retcode={rc} {message(resp)}"

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    @staticmethod
    def _same_uid(cookie: str) -> Optional[str]:
        from .core.cookie import parse_cookie
        d = parse_cookie(cookie)
        for k in ("account_id", "account_id_v2", "stuid", "stuid_v2",
                  "ltuid", "ltuid_v2"):
            if d.get(k):
                return d[k]
        return None

    def merge_same_uid_cookies(self, account_name: str, cookie: str) -> str:
        """凭证互补：其它账号若与本账号是同一米游社 UID，补全缺失的凭证字段。

        场景：扫码登录取得 v2 网页凭证（游戏签到用），手机号登录取得
        stoken（打卡用）；运行时自动合并，两个入口登录一次即可全功能。
        """
        from .core.cookie import cookie_to_str, parse_cookie
        my_uid = self._same_uid(cookie)
        if not my_uid:
            return cookie
        base = parse_cookie(cookie)
        for acc in self.config.accounts:
            name = acc.get("name", "")
            if not name or name == account_name:
                continue
            try:
                other = self.config.get_cookie(name)
            except (KeyError, OSError, ValueError):
                continue
            if self._same_uid(other) != my_uid:
                continue
            other_d = parse_cookie(other)
            changed = False
            for k, v in other_d.items():
                if k not in base and v:
                    base[k] = v
                    changed = True
            if changed:
                self.log.info(f"[{account_name}] 已合并账号「{name}」的凭证字段: "
                              f"{', '.join(sorted(set(other_d) - set(parse_cookie(cookie))))}")
        return cookie_to_str(base)

    def run_account(self, account_name: str,
                    run_games: bool = True,
                    run_bbs: bool = True,
                    run_activities: bool = True) -> List[TaskResult]:
        results: List[TaskResult] = []
        cookie = self.config.get_cookie(account_name)
        cookie = self.merge_same_uid_cookies(account_name, cookie)
        client = self.build_client()

        # Cookie 自动续期（stoken → cookie_token）
        refreshed = self.try_refresh_cookie_token(client, cookie)
        if refreshed and refreshed != cookie:
            self.log.info(f"[{account_name}] 已用 stoken 换发新的 cookie_token")
            self.config.add_or_update_account(account_name, refreshed)
            cookie = refreshed

        if run_games:
            self._notify(f"[{account_name}] 开始游戏每日签到…")
            results += GameSignTask(self.config, client, self.log).run(account_name, cookie)
        self._check_cancelled()
        if run_bbs and self.config.bbs_tasks().get("enabled", True):
            self._notify(f"[{account_name}] 开始米游币社区任务…")
            results += BbsTask(self.config, client, self.log).run(account_name, cookie)
        self._check_cancelled()
        if run_activities:
            try:
                act_results = ActivityTask(self.config, client,
                                           self.log).run(account_name, cookie)
                if act_results:
                    self._notify(f"[{account_name}] 开始活动打卡…")
                    results += act_results
            except TaskCancelled:
                raise
            except Exception as e:  # noqa: BLE001 - 活动异常不影响其它任务
                self.log.warn(f"[{account_name}] 活动打卡异常: {e!r}")

        self.config.set_last_run(account_name, datetime.date.today().isoformat())
        return results

    def _notify(self, msg: str) -> None:
        self.log.info(msg)
        if self.progress_cb:
            try:
                self.progress_cb(msg)
            except Exception:
                pass


def summarize(results: List[TaskResult]) -> str:
    n_ok = sum(1 for r in results if r.status == "success")
    n_skip = sum(1 for r in results if r.status == "skip")
    n_bad = len(results) - n_ok - n_skip
    return f"共 {len(results)} 项：成功 {n_ok}，跳过 {n_skip}，异常 {n_bad}"
