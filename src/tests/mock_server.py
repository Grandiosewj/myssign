"""本地 Mock 服务器：模拟米游社 / BBS 接口，用于端到端测试。

被测客户端通过 host_map 把 api-takumi.mihoyo.com / bbs-api.mihoyo.com /
public-data-api.mihoyo.com 重写到本服务器地址。
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict
from urllib.parse import urlparse

COOKIE_OK = ("account_id=123456789; cookie_token=faketoken123456; "
             "ltoken=fakeltoken; ltuid=123456789; login_ticket=faketicket; "
             "stoken=fakestoken123; stuid=123456789; mid=mid123")


class MockState:
    """按"已完成的动作"推进任务状态，而非调用次数。"""

    def __init__(self):
        self.lock = threading.Lock()
        self.sign_calls: Dict[str, int] = {}   # 游戏签到路径 -> 次数
        self.bbs_sign = 0
        self.bbs_view = 0
        self.bbs_upvote = 0
        self.bbs_share = 0
        self.qr_stat = "Init"                   # Init / Scanned / Confirmed / Expired
        self.qr_variant = "raw"                 # raw / ext / none（Confirmed 时登录数据位置）
        self.bbs_sign_attempts = 0              # signIn 调用次数
        self.signin_1034 = False                # 模拟打卡频率/风控限制

    def reset(self):
        with self.lock:
            self.sign_calls.clear()
            self.bbs_sign = self.bbs_view = self.bbs_upvote = self.bbs_share = 0
            self.qr_stat = "Init"
            self.qr_variant = "raw"
            self.bbs_sign_attempts = 0
            self.signin_1034 = False

    def bump(self, key: str) -> int:
        with self.lock:
            self.sign_calls[key] = self.sign_calls.get(key, 0) + 1
            return self.sign_calls[key]

    def bump_attr(self, name: str) -> int:
        with self.lock:
            setattr(self, name, getattr(self, name) + 1)
            return getattr(self, name)


STATE = MockState()

ROLE = [{
    "game_biz": "hk4e_cn", "game_uid": "100000001", "region": "cn_gf01",
    "nickname": "旅行者", "level": 60, "region_name": "天空岛",
    "is_chosen": True, "is_official": True,
}]

AWARDS = [
    {"icon": "", "name": "原石", "cnt": 60},
    {"icon": "", "name": "摩拉", "cnt": 30000},
    {"icon": "", "name": "精锻用魔矿", "cnt": 4},
    {"icon": "", "name": "冒险家的经验", "cnt": 3},
]


def missions_response() -> Dict[str, Any]:
    def state(mid: int, key: str, done: bool) -> Dict[str, Any]:
        return {"mission_id": mid, "mission_key": key, "is_get_award": done,
                "hint": ""}
    flags = [STATE.bbs_sign > 0, STATE.bbs_view > 0,
             STATE.bbs_upvote > 0, STATE.bbs_share > 0]
    points = 100 + 5 * sum(flags)
    return {
        "retcode": 0, "message": "OK",
        "data": {
            "total_points": points,
            "states": [state(58, "continuous_sign", flags[0]),
                       state(59, "view_post_0", flags[1]),
                       state(60, "post_up_0", flags[2]),
                       state(61, "share_post_0", flags[3]),
                       state(62, "bind_game_role_0", True),
                       state(64, "modify_signature_0", True)],
        },
    }


MISSIONS_V2 = {
    "retcode": 0, "message": "OK",
    "data": {
        "missions": [
            {"id": 58, "name": "打卡", "threshold": 1, "points": 30,
             "mission_key": "continuous_sign"},
            {"id": 59, "name": "浏览3个帖子", "threshold": 3, "points": 20,
             "mission_key": "view_post_0"},
            {"id": 60, "name": "完成5次点赞", "threshold": 5, "points": 30,
             "mission_key": "post_up_0"},
            {"id": 61, "name": "分享帖子", "threshold": 1, "points": 10,
             "mission_key": "share_post_0"},
        ],
        "more_missions": [
            {"id": 62, "name": "绑定游戏角色", "threshold": 1, "points": 80},
            {"id": 64, "name": "修改个性签名", "threshold": 1, "points": 80},
        ],
    },
}


class Handler(BaseHTTPRequestHandler):
    server_version = "MockMys/1.0"

    def log_message(self, *args):  # 静默
        pass

    def _send(self, obj: Dict[str, Any]):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_cookies(self, obj: Dict[str, Any], cookies: Dict[str, str]):
        """发送 JSON 响应并附带 Set-Cookie 头（扫码登录确认场景）。"""
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        for name, value in cookies.items():
            self.send_header("Set-Cookie", f"{name}={value}; Path=/; HttpOnly")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", 0) or 0)
        if not length:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        if path.endswith("/binding/api/getUserGameRolesByCookie"):
            self._send({"retcode": 0, "message": "OK", "data": {"list": ROLE}})
        elif path.endswith("/account/auth/api/getCookieAccountInfoBySToken"):
            self._send({"retcode": 0, "message": "OK",
                        "data": {"cookie_token": "refreshedtoken",
                                 "ltoken": "newltoken"}})
        elif path.endswith("/auth/api/getCookieAccountInfoBySToken"):
            self._send({"retcode": 0, "message": "OK",
                        "data": {"uid": "123456789", "cookie_token": "ct_from_qr"}})
        elif path.endswith("/account/auth/api/getLTokenBySToken"):
            self._send({"retcode": 0, "message": "OK",
                        "data": {"ltoken": "lt_from_qr"}})
        elif path.endswith("/event/luna/info") or path.endswith("/event/luna/zzz/info"):
            from urllib.parse import parse_qs
            qs = parse_qs(urlparse(self.path).query)
            act_id = (qs.get("act_id") or [""])[0]
            signed = (STATE.sign_calls.get(f"/event/luna/sign:{act_id}", 0) > 0
                      or STATE.sign_calls.get(f"/event/luna/zzz/sign:{act_id}", 0) > 0)
            self._send({"retcode": 0, "message": "OK", "data": {
                "is_sign": signed, "total_sign_day": 4 if signed else 3,
                "today": "2025-06-01"}})
        elif path.endswith("/event/luna/home"):
            self._send({"retcode": 0, "message": "OK", "data": {"awards": AWARDS}})
        elif path.endswith("/apihub/sapi/getUserMissionsState"):
            self._send(missions_response())
        elif path.endswith("/apihub/api/getMissions"):
            self._send(MISSIONS_V2)
        elif path.endswith("/apihub/api/getUserMissionsState"):
            self._send(missions_response())
        elif path.endswith("/apihub/api/querySignInStatus"):
            self._send({"retcode": 0, "message": "OK",
                        "data": {"is_signed": STATE.bbs_sign > 0}})
        elif path.endswith("/painter/wapi/getRecentForumPostList"):
            posts = [{"post": {"post_id": str(1000 + i), "subject": f"测试帖子{i}"},
                      "user": {}} for i in range(8)]
            self._send({"retcode": 0, "message": "OK", "data": {"list": posts}})
        elif path.endswith("/post/wapi/getPostFull"):
            STATE.bump_attr("bbs_view")
            self._send({"retcode": 0, "message": "OK", "data": {
                "post": {"post_id": "1000", "subject": "测试帖子"}}})
        elif path.endswith("/apihub/api/getShareConf"):
            STATE.bump_attr("bbs_share")
            self._send({"retcode": 0, "message": "OK", "data": {"url": "https://t/1"}})
        elif path.endswith("/post/api/getForumPostList"):
            posts = [{"post": {"post_id": str(1000 + i), "subject": f"测试帖子{i}"},
                      "user": {}} for i in range(8)]
            self._send({"retcode": 0, "message": "OK", "data": {"list": posts}})
        elif "/post/api/getPostFull" in path:
            STATE.bump_attr("bbs_view")
            self._send({"retcode": 0, "message": "OK", "data": {
                "post": {"post_id": "1000", "subject": "测试帖子"}}})
        elif "/apihub/api/getShareConf" in path:
            STATE.bump_attr("bbs_share")
            self._send({"retcode": 0, "message": "OK", "data": {"url": "https://t/1"}})
        else:
            self._send({"retcode": -1, "message": f"unknown GET {path}"})

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        body = self._read_body()
        if path.endswith("/device-fp/api/getFp"):
            self._send({"retcode": 0, "message": "OK",
                        "data": {"code": 200, "msg": "ok",
                                 "device_fp": "38d7f86f2c07e"}})
        elif path.endswith("/account/ma-cn-verifier/verifier/createLoginCaptcha"):
            self._send({"retcode": 0, "message": "OK",
                        "data": {"sent_new": True, "countdown": 60,
                                 "action_type": "login_by_mobile_captcha"}})
        elif path.endswith("/account/ma-cn-passport/app/loginByMobileCaptcha"):
            self._send({"retcode": 0, "message": "OK", "data": {
                "token": {"token_type": 1, "token": "stoken_sms"},
                "user_info": {"aid": "123456789", "mid": "mid123"},
                "login_ticket": "lt_sms"}})
        elif path.endswith("/account/ma-cn-passport/web/createQRLogin"):
            self._send({"retcode": 0, "message": "OK", "data": {
                "url": "https://user.mihoyo.com/login-platform/mobile.html"
                       "?expire=9999999999&tk=WEBTICKET&token_types=4",
                "ticket": "WEBTICKET"}})
        elif path.endswith("/account/ma-cn-passport/web/queryQRLoginStatus"):
            if STATE.qr_stat == "Expired":
                self._send({"retcode": -3501, "message": "二维码已失效，请刷新",
                            "data": None})
            else:
                status = {"Init": "Created", "Scanned": "Scanned",
                          "Confirmed": "Confirmed"}.get(STATE.qr_stat, "Created")
                payload = {"status": status, "app_id": "bll8iq97cem8",
                           "client_type": 4, "tokens": [], "user_info": None}
                if status == "Confirmed":
                    self._send_cookies(
                        {"retcode": 0, "message": "OK", "data": payload}, {
                            "account_id": "123456789",
                            "mid": "mid123",
                            "ltoken_v2": "ltv2_from_web",
                            "ltuid_v2": "123456789",
                            "ltmid_v2": "mid123",
                            "cookie_token_v2": "ctv2_from_web",
                        })
                else:
                    self._send({"retcode": 0, "message": "OK", "data": payload})
        elif path.endswith("/hk4e_cn/combo/panda/qrcode/fetch"):
            self._send({"retcode": 0, "message": "OK", "data": {
                "url": "https://user.mihoyo.com/qr_code_in_game.html"
                       "?app_id=8&app_name=test&ticket=TESTTICKET"}})
        elif path.endswith("/hk4e_cn/combo/panda/qrcode/query"):
            if STATE.qr_stat == "Expired":
                self._send({"retcode": -106, "message": "ExpiredCode", "data": None})
            elif STATE.qr_stat == "Confirmed":
                if STATE.qr_variant == "ext":
                    payload = {"proto": "Account", "raw": "",
                               "ext": '{"uid":"123456789","game_token":"game_token_from_qr"}'}
                elif STATE.qr_variant == "none":
                    payload = {"proto": "Account", "raw": "", "ext": ""}
                else:
                    payload = {"proto": "Account",
                               "raw": '{"uid":"123456789","token":"game_token_from_qr"}',
                               "ext": ""}
                self._send({"retcode": 0, "message": "OK", "data": {
                    "stat": "Confirmed", "payload": payload}})
            else:
                self._send({"retcode": 0, "message": "OK", "data": {
                    "stat": STATE.qr_stat,
                    "payload": {"proto": "Raw", "raw": "", "ext": ""}}})
        elif path.endswith("/event/luna/sign") or path.endswith("/event/luna/zzz/sign"):
            key = f"{path}:{body.get('act_id', '')}"
            n = STATE.bump(key)
            if n == 1:
                self._send({"retcode": 0, "message": "OK", "data": {"success": 0}})
            else:
                self._send({"retcode": -5003, "message": "旅行者，你今天已经签到啦~",
                            "data": None})
        elif path.endswith("/apihub/app/api/signIn"):
            STATE.bbs_sign_attempts += 1
            if STATE.signin_1034:
                self._send({"retcode": 1034, "message": "操作过于频繁", "data": None})
            else:
                STATE.bump_attr("bbs_sign")
                self._send({"retcode": 0, "message": "OK", "data": {"points": 20}})
        elif path.endswith("/apihub/api/upvotePost"):
            STATE.bump_attr("bbs_upvote")
            self._send({"retcode": 0, "message": "OK", "data": None})
        elif path.endswith("/account/ma-cn-session/app/getTokenByGameToken"):
            self._send({"retcode": 0, "message": "OK", "data": {
                "token": {"token_type": 1, "token": "stoken_from_qr"},
                "user_info": {"aid": "123456789", "mid": "mid123"}}})
        elif path.endswith("/apihub/sapi/upvotePost"):
            STATE.bump_attr("bbs_upvote")
            self._send({"retcode": 0, "message": "OK", "data": None})
        else:
            self._send({"retcode": -1, "message": f"unknown POST {path}"})


def start_server(port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server


if __name__ == "__main__":
    srv = start_server(8799)
    print(f"mock server at http://127.0.0.1:{srv.server_address[1]}")
    threading.Event().wait()
