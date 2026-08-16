"""手机验证码登录（stoken 取得）端到端测试。"""

import base64
import os
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

from myssign.core.config import Config  # noqa: E402
from myssign.core.logger import AppLogger  # noqa: E402
from myssign.core.smslogin import SmsLogin, SmsLoginError, rsa_encrypt  # noqa: E402
from myssign.runner import Runner  # noqa: E402
from tests import mock_server  # noqa: E402


class SmsLoginTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = mock_server.start_server(0)
        cls.port = cls.server.server_address[1]
        tmp = tempfile.mkdtemp(prefix="myssign_sms_")
        cls.cfg = Config(os.path.join(tmp, "config.json"))
        host = f"http://127.0.0.1:{cls.port}"
        cls.cfg.advanced()["host_map"] = {
            "https://passport-api.mihoyo.com": host,
            "https://api-takumi.mihoyo.com": host,
            "https://bbs-api.miyoushe.com": host,
        }
        cls.cfg.advanced()["random_delay"] = [0, 0]
        cls.cfg.save()
        cls.log = AppLogger("sms_test")

    def _sms(self):
        return SmsLogin(Runner(self.cfg, self.log).build_client(), log=self.log)

    def test_rsa_encrypt(self):
        out = rsa_encrypt("+86")
        self.assertTrue(base64.b64decode(out))
        self.assertNotIn("+86", out)

    def test_send_code(self):
        ok, msg = self._sms().send_code("13800138000")
        self.assertTrue(ok, msg)

    def test_login_and_build_cookie(self):
        sms = self._sms()
        info = sms.login("13800138000", "123456")
        self.assertEqual(info["stoken"], "stoken_sms")
        self.assertEqual(info["uid"], "123456789")
        self.assertEqual(info["mid"], "mid123")

        cookie = sms.build_cookie("13800138000", "123456")
        for fragment in ("stoken=stoken_sms", "stuid=123456789", "mid=mid123",
                         "cookie_token=ct_from_qr", "ltoken=lt_from_qr",
                         "login_ticket=lt_sms"):
            self.assertIn(fragment, cookie)
        # 换出的 Cookie 应能通过账号校验
        runner = Runner(self.cfg, self.log)
        ok, nickname, msg = runner.validate_cookie(cookie)
        self.assertTrue(ok, msg)
        self.assertEqual(nickname, "旅行者")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()


if __name__ == "__main__":
    unittest.main()
