"""米游币社区任务打卡（新版 v2 凭证接口，bbs-api.miyoushe.com）。

2026 年现行接口（与米游社网页版一致，支持 cookie_token_v2 登录态）：

- GET  /apihub/api/getMissions            任务清单（id/name/threshold/points）
- GET  /apihub/api/getUserMissionsState   任务状态（is_get_award/total_points）
- GET  /apihub/api/querySignInStatus      打卡状态
- GET  /painter/wapi/getRecentForumPostList  帖子列表
- GET  /post/wapi/getPostFull?post_id=..  浏览帖子（mission 59）
- POST /apihub/api/upvotePost {post_id, is_cancel:false}  点赞（mission 60）
- GET  /apihub/api/getShareConf?entity_type=1&entity_id=.. 分享（mission 61）
- POST /apihub/app/api/signIn             打卡（mission 58，App 系接口，
  网页版凭证下可能被拒，失败仅告警不影响其它任务）

请求头要求（写接口强制）：x-rpc-device_id / x-rpc-device_fp / x-rpc-client_type=5
/ x-rpc-app_version / DS(LK2)。

设计取向（安全/克制）：只自动执行"打卡/浏览/点赞/分享"这类无内容产出任务，
不在社区自动发帖或评论。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core import ds
from ..core.client import (ClientError, MiyoClient, TaskCancelled, data_of,
                           is_ok, message, retcode)
from ..core.config import Config
from ..core.cookie import parse_cookie
from ..core.device import UA_ANDROID_APP, UA_WEB_MYS, ensure_device
from ..core.logger import AppLogger
from .base import BaseTask, TaskResult
from .games import load_game_defs

BBS_BASE = "https://bbs-api.miyoushe.com"
WEB_APP_VERSION = "2.102.1"

# mission_id -> 显示名 / 兜底阈值
_MISSIONS = {
    58: ("打卡", 1),
    59: ("浏览帖子", 3),
    60: ("点赞帖子", 5),
    61: ("分享帖子", 1),
}

# 「全部版块」模式下遍历的游戏讨论区（forum_id 与米游社一致）
ALL_FORUMS = (26, 52, 1, 37, 57)

# 打卡 App 接口的 Android 请求头（旧协议，v2 凭证可能被拒）
_ANDROID_APP_VERSION = "2.36.1"


class BbsTask(BaseTask):
    name = "米游币社区任务"

    def __init__(self, config: Config, client: MiyoClient, log: AppLogger):
        super().__init__(config, client, log)
        self.cfg = config.bbs_tasks()

    # ------------------------------------------------------------------
    def _web_headers(self, account_cfg: Dict[str, Any]) -> Dict[str, str]:
        device = ensure_device(account_cfg, self.client)
        return {
            "User-Agent": UA_WEB_MYS,
            "Referer": "https://www.miyoushe.com/",
            "x-rpc-client_type": "5",
            "x-rpc-app_version": WEB_APP_VERSION,
            "x-rpc-device_id": device["device_id"],
            "x-rpc-device_fp": device["device_fp"],
            "DS": ds.ds_web_lk2(),
        }

    @staticmethod
    def _android_headers(cookie: str, body: Optional[Dict] = None) -> Dict[str, str]:
        import uuid
        device_id = str(uuid.uuid3(uuid.NAMESPACE_URL, cookie)).replace("-", "").upper()
        return {
            "User-Agent": UA_ANDROID_APP,
            "Referer": "https://app.mihoyo.com",
            "x-rpc-channel": "miyousheluodi",
            "x-rpc-client_type": "2",
            "x-rpc-app_version": _ANDROID_APP_VERSION,
            "x-rpc-device_id": device_id,
            "DS": ds.ds_android_new(body),
        }

    # ------------------------------------------------------------------
    def get_missions(self, cookie: str, headers: Dict[str, str]) -> Dict[int, Dict]:
        resp = self.client.get(f"{BBS_BASE}/apihub/api/getMissions",
                               headers=headers, cookies={"Cookie": cookie})
        if not is_ok(resp):
            raise ClientError(f"获取任务清单失败: retcode={retcode(resp)} {message(resp)}")
        data = data_of(resp) or {}
        missions = (data.get("missions") or []) + (data.get("more_missions") or [])
        return {int(m.get("id")): m for m in missions if m.get("id")}

    def get_states(self, cookie: str, headers: Dict[str, str]) -> Dict[str, Any]:
        resp = self.client.get(f"{BBS_BASE}/apihub/api/getUserMissionsState",
                               headers=headers, cookies={"Cookie": cookie})
        if not is_ok(resp):
            raise ClientError(f"获取任务状态失败: retcode={retcode(resp)} {message(resp)}")
        data = data_of(resp) or {}
        states = data.get("states") or []
        done = {int(s.get("mission_id")): bool(s.get("is_get_award"))
                for s in states if s.get("mission_id") is not None}
        return {"done": done, "total_points": int(data.get("total_points", 0) or 0)}

    def do_signin(self, cookie: str, gids: str) -> Dict[str, Any]:
        """打卡（App 系接口，需要 stoken 登录态：手机验证码登录可取得）。"""
        body = {"gids": gids}
        headers = self._android_headers(cookie, body)
        auth_cookie = self._stoken_cookie(cookie)
        return self.client.post(
            f"{BBS_BASE}/apihub/app/api/signIn",
            json_body=body,
            headers=headers,
            cookies={"Cookie": auth_cookie or cookie}, allow_retry=False)

    @staticmethod
    def _stoken_cookie(cookie: str) -> str:
        """从完整 Cookie 提取 stoken 认证字段（stuid/mid/stoken）。"""
        d = parse_cookie(cookie)
        stoken = d.get("stoken") or d.get("stoken_v2") or ""
        uid = d.get("stuid") or d.get("stuid_v2") or d.get("account_id") or ""
        mid = d.get("mid", "")
        if not stoken or not uid:
            return ""
        parts = [f"stuid={uid}", f"stoken={stoken}"]
        if mid:
            parts.append(f"mid={mid}")
        return "; ".join(parts)

    @staticmethod
    def _enabled_gids(config: Config) -> List[str]:
        """按启用顺序返回各游戏的 bbs_gids（打卡依次尝试）。"""
        game_defs = load_game_defs()
        gids: List[str] = []
        for key, game in game_defs.items():
            if not game.get("enabled", True) or not config.games().get(key, True):
                continue
            gid = str(game.get("bbs_gids", "")).strip()
            if gid and gid not in gids:
                gids.append(gid)
        return gids

    def get_posts(self, cookie: str, headers: Dict[str, str],
                  forum_id: int, count: int = 20) -> List[Dict[str, Any]]:
        resp = self.client.get(
            f"{BBS_BASE}/painter/wapi/getRecentForumPostList",
            params={"forum_id": str(forum_id), "is_hot": "false",
                    "page_size": str(count), "sort_type": "1"},
            headers=headers, cookies={"Cookie": cookie})
        if not is_ok(resp):
            raise ClientError(f"获取帖子列表失败: retcode={retcode(resp)} {message(resp)}")
        data = data_of(resp) or {}
        posts = []
        for item in data.get("list", []) or []:
            p = item.get("post", item) or {}
            if p.get("post_id"):
                posts.append({"post_id": str(p["post_id"]),
                              "subject": str(p.get("subject", ""))[:20]})
        return posts

    def do_view(self, cookie: str, headers: Dict[str, str],
                post: Dict[str, Any]) -> Dict[str, Any]:
        return self.client.get(f"{BBS_BASE}/post/wapi/getPostFull",
                               params={"post_id": post["post_id"]},
                               headers=headers, cookies={"Cookie": cookie})

    def do_upvote(self, cookie: str, headers: Dict[str, str],
                  post: Dict[str, Any]) -> Dict[str, Any]:
        return self.client.post(
            f"{BBS_BASE}/apihub/api/upvotePost",
            json_body={"post_id": post["post_id"], "is_cancel": False},
            headers=headers, cookies={"Cookie": cookie}, allow_retry=False)

    def do_share(self, cookie: str, headers: Dict[str, str],
                 post: Dict[str, Any]) -> Dict[str, Any]:
        return self.client.get(f"{BBS_BASE}/apihub/api/getShareConf",
                               params={"entity_type": "1", "entity_id": post["post_id"]},
                               headers=headers, cookies={"Cookie": cookie})

    # ------------------------------------------------------------------
    def run(self, account_name: str, cookie: str) -> List[TaskResult]:
        results: List[TaskResult] = []
        cfg = self.cfg
        gids = str(cfg.get("gids", "2"))
        forum_id = int(cfg.get("forum_id", 26))
        account_cfg = self.config.find_account(account_name) or {}
        headers = self._web_headers(account_cfg)

        try:
            missions = self.get_missions(cookie, headers)
            states = self.get_states(cookie, headers)
        except ClientError as e:
            return [TaskResult(self.name, "error", str(e))]

        done: Dict[int, bool] = states["done"]
        before = states["total_points"]

        def threshold(mid: int, default: int) -> int:
            m = missions.get(mid) or {}
            try:
                return int(m.get("threshold") or default)
            except (TypeError, ValueError):
                return default

        # 58 打卡（App 系接口，需 stoken 登录态）
        # 注意：每日打卡任务只需成功一次，官方对 signIn 有单日调用配额，
        # 因此每次执行仅尝试一次（取第一个启用游戏），避免耗尽配额触发 1034。
        if cfg.get("sign", True) and not done.get(58, False):
            gids_list = self._enabled_gids(self.config) or [gids]
            first_gid = gids_list[0]
            try:
                resp = self.do_signin(cookie, first_gid)
                rc = retcode(resp)
                if rc == 0 or rc in (-5003, -500):
                    self.log.info(f"[{account_name}] 打卡成功 (gids={first_gid}): "
                                  f"{message(resp, 'OK')}")
                elif rc == 1034:
                    results.append(TaskResult(
                        "打卡", "warn",
                        "受频率/风控限制(1034)：今日可能已打卡或操作次数已达上限，"
                        "建议明日再试或前往米游社 App 手动打卡"))
                else:
                    self.log.warn(f"[{account_name}] 打卡尝试 (gids={first_gid}) 失败: "
                                  f"retcode={rc} {message(resp)}")
                    results.append(TaskResult(
                        "打卡", "warn",
                        "打卡接口需要 stoken 登录态（请用「手机号登录」方式登录一次；"
                        "或已在米游社 App 内完成打卡）"))
            except TaskCancelled:
                raise
            except ClientError as e:
                self.log.warn(f"[{account_name}] 打卡尝试异常: {e}")
                results.append(TaskResult("打卡", "warn", f"打卡失败: {e}"))
        else:
            self.log.info(f"[{account_name}] 米游社打卡今日已完成")

        # 59/60/61 浏览/点赞/分享（共用一批帖子；「全部版块」时遍历各游戏讨论区）
        posts: List[Dict[str, Any]] = []
        need_posts = ((cfg.get("view", True) and not done.get(59, False)) or
                      (cfg.get("upvote", True) and not done.get(60, False)) or
                      (cfg.get("share", True) and not done.get(61, False)))
        if need_posts:
            forum_ids = list(ALL_FORUMS) if forum_id == 0 else [forum_id]
            seen: set = set()
            for fid in forum_ids:
                try:
                    per = 6 if forum_id == 0 else 20
                    got = self.get_posts(cookie, headers, fid, count=per)
                    for p in got:
                        if p["post_id"] not in seen:
                            seen.add(p["post_id"])
                            posts.append(p)
                    if forum_id == 0:
                        self.log.info(f"[{account_name}] 已获取版块 {fid} 的帖子 "
                                      f"({len(got)} 篇)")
                except ClientError as e:
                    self.log.warn(f"[{account_name}] 版块 {fid} 帖子获取失败: {e}")
                if forum_id == 0 and len(posts) >= 24:
                    break
            if not posts:
                results.append(TaskResult("帖子列表", "warn", "未获取到帖子，浏览/点赞/分享任务跳过"))

        if cfg.get("view", True) and not done.get(59, False) and posts:
            n = threshold(59, cfg.get("view_count", 3))
            ok = 0
            for post in posts[:n]:
                try:
                    if retcode(self.do_view(cookie, headers, post)) == 0:
                        ok += 1
                except ClientError:
                    pass
            self.log.info(f"[{account_name}] 浏览帖子 {ok}/{n}")

        if cfg.get("upvote", True) and not done.get(60, False) and posts:
            n = threshold(60, cfg.get("upvote_count", 5))
            ok = 0
            for post in posts[:n]:
                try:
                    if retcode(self.do_upvote(cookie, headers, post)) == 0:
                        ok += 1
                except ClientError:
                    pass
            self.log.info(f"[{account_name}] 点赞帖子 {ok}/{n}")

        if cfg.get("share", True) and not done.get(61, False) and posts:
            try:
                resp = self.do_share(cookie, headers, posts[0])
                self.log.info(f"[{account_name}] 分享帖子: retcode={retcode(resp)} "
                              f"{message(resp)}")
            except ClientError as e:
                results.append(TaskResult("分享帖子", "warn", f"分享失败: {e}"))

        # 汇总：重新查询状态
        try:
            final = self.get_states(cookie, headers)
            final_done = final["done"]
            after = final["total_points"]
            gained = after - before
            detail_parts = []
            for mid, (label, _) in _MISSIONS.items():
                mark = "✓" if final_done.get(mid, False) else "✗"
                detail_parts.append(f"{label}{mark}")
            detail = "，".join(detail_parts) + f"；米游币 {before}→{after} (+{gained})"
            status = "success" if all(final_done.get(m, False)
                                      for m in _MISSIONS) else "warn"
            results.append(TaskResult(self.name, status, detail))
        except ClientError as e:
            results.append(TaskResult(self.name, "warn", f"状态汇总失败: {e}"))
        return results
