"""手机验证码登录（米哈游通行证短信通道，可取得 SToken）。

流程（参考 starudream/miyoushe-task）：
1. POST passport-api.mihoyo.com/account/ma-cn-verifier/verifier/createLoginCaptcha
   {"area_code": RSA("+86"), "mobile": RSA(手机号)} → 发送短信验证码
   （风控时可能返回 x-rpc-aigis 挑战，需先人工在浏览器登录一次）
2. POST passport-api.mihoyo.com/account/ma-cn-passport/app/loginByMobileCaptcha
   {"area_code": RSA, "mobile": RSA,
    "action_type": "login_by_mobile_captcha", "captcha": 验证码}
   → data.token.token（SToken）、data.user_info.mid、data.login_ticket
3. SToken → cookie_token / ltoken（见 convert 步骤），拼完整 Cookie。

与扫码登录互补：扫码登录（网页凭证）可做游戏签到；短信登录取得的 SToken
可打通米游社打卡等 App 系接口。
"""

from __future__ import annotations

import base64
import uuid
from typing import Any, Dict, Optional, Tuple

import rsa

from . import ds
from .client import MiyoClient, data_of, is_ok, message, retcode

SEND_URL = ("https://passport-api.mihoyo.com/account/ma-cn-verifier/verifier/"
            "createLoginCaptcha")
LOGIN_URL = ("https://passport-api.mihoyo.com/account/ma-cn-passport/app/"
             "loginByMobileCaptcha")
CTOKEN_URL = "https://api-takumi.mihoyo.com/auth/api/getCookieAccountInfoBySToken"
LTOKEN_URL = "https://passport-api.mihoyo.com/account/auth/api/getLTokenBySToken"

APP_VERSION = "2.81.1"
APP_ID = "bll8iq97cem8"

_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDDvekdPMHN3AYhm/vktJT+YJr7
cI5DcsNKqdsx5DZX0gDuWFuIjzdwButrIYPNmRJ1G8ybDIF7oDW2eEpm5sMbL9zs
9ExXCdvqrn51qELbqj0XxtMTIpaCHFSI50PfPpTFV9Xt/hmyVwokoOXFlAEgCn+Q
CgGs52bFoYMtyi+xEQIDAQAB
-----END PUBLIC KEY-----"""


def rsa_encrypt(text: str) -> str:
    """米哈游登录接口的 RSA 加密（PKCS1v15，公钥为 App 内置公钥）。"""
    key = rsa.PublicKey.load_pkcs1_openssl_pem(_PUBLIC_KEY_PEM.encode())
    return base64.b64encode(rsa.encrypt(text.encode("utf-8"), key)).decode("ascii")


class SmsLoginError(Exception):
    """短信登录流程错误。"""


class SmsLogin:
    """一次短信登录会话。"""

    def __init__(self, client: MiyoClient, device_id: Optional[str] = None,
                 log=None):
        self.client = client
        self.device_id = device_id or uuid.uuid4().hex
        self.log = log

    def _info(self, msg: str) -> None:
        if self.log is not None:
            try:
                self.log.info(msg)
            except Exception:
                pass

    def _headers(self) -> Dict[str, str]:
        return {
            "User-Agent": (
                "Mozilla/5.0 (Linux; Android 13; 22011211C Build/TP1A.220624.014; wv) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 "
                f"Chrome/104.0.5112.97 Mobile Safari/537.36 miHoYoBBS/{APP_VERSION}"
            ),
            "Referer": "https://app.mihoyo.com",
            "x-rpc-app_version": APP_VERSION,
            "x-rpc-app_id": APP_ID,
            "x-rpc-verify_key": APP_ID,
            "x-rpc-client_type": "2",
            "x-rpc-device_id": self.device_id,
            "x-rpc-device_name": "Xiaomi 22011211C",
            "x-rpc-device_model": "22011211C",
            "x-rpc-sys_version": "13",
            "x-rpc-channel": "miyousheluodi",
            "Content-Type": "application/json",
            "DS": ds.ds_app_qvu(),
        }

    # ------------------------------------------------------------------
    def send_code(self, phone: str) -> Tuple[bool, str]:
        """发送短信验证码。返回 (成功, 说明)。"""
        resp = self.client.post(
            SEND_URL,
            json_body={"area_code": rsa_encrypt("+86"),
                       "mobile": rsa_encrypt(phone)},
            headers=self._headers(), allow_retry=False)
        self._info(f"[短信登录] 发送验证码: retcode={retcode(resp)} "
                   f"{message(resp)}")
        rc = retcode(resp)
        if rc == 0:
            data = data_of(resp) or {}
            cd = int(data.get("countdown", 0) or 0)
            return True, f"验证码已发送（约 {cd}s 内可重发）"
        if rc in (2001, -3101):
            return False, "验证码发送过于频繁，请稍后再试"
        return False, f"发送失败: retcode={rc} {message(resp, '触发风控请先在浏览器登录米游社一次')}"

    def login(self, phone: str, code: str) -> Dict[str, str]:
        """验证码登录。返回 {stoken, stoken_is_v2, uid, mid, login_ticket}。"""
        resp = self.client.post(
            LOGIN_URL,
            json_body={"area_code": rsa_encrypt("+86"),
                       "mobile": rsa_encrypt(phone),
                       "action_type": "login_by_mobile_captcha",
                       "captcha": str(code)},
            headers=self._headers(), allow_retry=False)
        self._info(f"[短信登录] 登录: retcode={retcode(resp)} {message(resp)}")
        if retcode(resp) != 0:
            raise SmsLoginError(f"验证码登录失败: retcode={retcode(resp)} "
                                f"{message(resp)}")
        data = data_of(resp) or {}
        token = (data.get("token") or {}).get("token", "")
        user_info = data.get("user_info") or {}
        uid = str(user_info.get("aid", ""))
        mid = str(user_info.get("mid", ""))
        login_ticket = str(data.get("login_ticket", ""))
        if not token or not uid:
            raise SmsLoginError(f"登录响应缺少凭证: {str(data)[:120]}")
        return {"stoken": token,
                "stoken_is_v2": token.startswith("v2_"),
                "uid": uid, "mid": mid, "login_ticket": login_ticket}

    # ------------------------------------------------------------------
    def build_cookie(self, phone: str, code: str) -> str:
        """验证码登录并拼装完整 Cookie（stoken + cookie_token + ltoken）。"""
        info = self.login(phone, code)
        stoken, uid, mid, lt = (info["stoken"], info["uid"], info["mid"],
                                info["login_ticket"])
        is_v2 = info["stoken_is_v2"]

        # stoken 的 Cookie 字段名（v1: stoken/stuid; v2: stoken_v2/stuid_v2）
        stoken_key = "stoken_v2" if is_v2 else "stoken"
        stuid_key = "stuid_v2" if is_v2 else "stuid"
        auth_cookie = f"stuid={uid};stoken={stoken}"
        if mid:
            auth_cookie = f"stuid={uid};mid={mid};stoken={stoken}"

        # 1) stoken → cookie_token（v1 接口，stoken_v2 也兼容）
        resp = self.client.get(
            CTOKEN_URL,
            params={"stoken": stoken, "uid": uid},
            headers=self._headers(),
            cookies={"Cookie": auth_cookie}, allow_retry=False)
        self._info(f"[短信登录] 换 CookieToken: retcode={retcode(resp)}")
        cookie_token = ""
        if retcode(resp) == 0:
            cookie_token = ((data_of(resp) or {}).get("cookie_token") or "").strip()

        # 2) stoken → ltoken
        ltoken = ""
        try:
            resp2 = self.client.get(
                LTOKEN_URL,
                params={"stoken": stoken, "uid": uid},
                headers=self._headers(),
                cookies={"Cookie": auth_cookie}, allow_retry=False)
            self._info(f"[短信登录] 换 LToken: retcode={retcode(resp2)}")
            if retcode(resp2) == 0:
                ltoken = ((data_of(resp2) or {}).get("ltoken") or "").strip()
        except Exception:  # noqa: BLE001
            pass

        parts = []
        if cookie_token:
            parts += [f"account_id={uid}", f"cookie_token={cookie_token}"]
        if ltoken:
            parts += [f"ltoken={ltoken}", f"ltuid={uid}"]
        parts += [f"{stoken_key}={stoken}", f"{stuid_key}={uid}"]
        if mid:
            parts.append(f"mid={mid}")
        if lt:
            parts.append(f"login_ticket={lt}")
        if not parts:
            raise SmsLoginError("未能拼装出有效 Cookie")
        return "; ".join(parts)
