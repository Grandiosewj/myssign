"""扫码登录端到端测试：passport 网页扫码（web，默认）+ panda 旧通道（legacy）。"""

import os
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

from myssign.core.config import Config  # noqa: E402
from myssign.core.logger import AppLogger  # noqa: E402
from myssign.core.qrlogin import QrLogin, QrLoginError, sanitize  # noqa: E402
from myssign.runner import Runner  # noqa: E402
from tests import mock_server  # noqa: E402


class QrLoginTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = mock_server.start_server(0)
        cls.port = cls.server.server_address[1]
        tmp = tempfile.mkdtemp(prefix="myssign_qr_")
        cls.cfg = Config(os.path.join(tmp, "config.json"))
        host = f"http://127.0.0.1:{cls.port}"
        cls.cfg.advanced()["host_map"] = {
            "https://passport-api.miyoushe.com": host,
            "https://hk4e-sdk.mihoyo.com": host,
            "https://api-takumi.mihoyo.com": host,
            "https://passport-api.mihoyo.com": host,
            "https://bbs-api.mihoyo.com": host,
            "https://public-data-api.mihoyo.com": host,
        }
        cls.cfg.advanced()["random_delay"] = [0, 0]
        cls.cfg.save()
        cls.log = AppLogger("qr_test")

    def setUp(self):
        mock_server.STATE.reset()

    def _client(self):
        return Runner(self.cfg, self.log).build_client()

    # ---------------------- web（passport）主流程 ----------------------
    def test_web_create(self):
        qr = QrLogin(self._client())
        url, ticket = qr.create()
        self.assertIn("tk=WEBTICKET", url)
        self.assertEqual(ticket, "WEBTICKET")

    def test_web_query_states_and_cookies(self):
        qr = QrLogin(self._client())
        _, ticket = qr.create()
        self.assertEqual(qr.query(ticket)["stat"], "Init")
        mock_server.STATE.qr_stat = "Scanned"
        self.assertEqual(qr.query(ticket)["stat"], "Scanned")
        mock_server.STATE.qr_stat = "Confirmed"
        result = qr.query(ticket)
        self.assertEqual(result["stat"], "Confirmed")
        self.assertIn("cookie_token_v2", result["cookies"])
        self.assertIn("ltoken_v2", result["cookies"])
        self.assertEqual(result["cookies"]["account_id"], "123456789")

    def test_web_query_expired(self):
        qr = QrLogin(self._client())
        _, ticket = qr.create()
        mock_server.STATE.qr_stat = "Expired"
        self.assertEqual(qr.query(ticket)["stat"], "Expired")

    def test_web_build_cookie_and_validate(self):
        qr = QrLogin(self._client())
        _, ticket = qr.create()
        mock_server.STATE.qr_stat = "Confirmed"
        result = qr.query(ticket)
        cookie = QrLogin.build_web_cookie(result["cookies"])
        for fragment in ("account_id=123456789", "cookie_token_v2=ctv2_from_web",
                         "ltoken_v2=ltv2_from_web", "ltuid_v2=123456789",
                         "ltmid_v2=mid123", "mid=mid123"):
            self.assertIn(fragment, cookie)
        # 换出的 v2 Cookie 应能通过账号校验（走 binding 接口）
        runner = Runner(self.cfg, self.log)
        ok, nickname, msg = runner.validate_cookie(cookie)
        self.assertTrue(ok, msg)
        self.assertEqual(nickname, "旅行者")

    # ---------------------- legacy（panda）兼容流程 ----------------------
    def _legacy(self):
        return QrLogin(self._client(), mode="legacy")

    def test_legacy_create(self):
        qr = self._legacy()
        url, ticket = qr.create()
        self.assertIn("ticket=TESTTICKET", url)
        self.assertEqual(ticket, "TESTTICKET")

    def test_legacy_query_states(self):
        qr = self._legacy()
        _, ticket = qr.create()
        self.assertEqual(qr.query(ticket)["stat"], "Init")
        mock_server.STATE.qr_stat = "Scanned"
        self.assertEqual(qr.query(ticket)["stat"], "Scanned")
        mock_server.STATE.qr_stat = "Confirmed"
        result = qr.query(ticket)
        self.assertEqual(result["stat"], "Confirmed")
        self.assertEqual(result["raw"]["uid"], "123456789")
        self.assertEqual(result["raw"]["token"], "game_token_from_qr")

    def test_legacy_query_expired(self):
        qr = self._legacy()
        _, ticket = qr.create()
        mock_server.STATE.qr_stat = "Expired"
        self.assertEqual(qr.query(ticket)["stat"], "Expired")

    def test_legacy_ext_variant(self):
        qr = self._legacy()
        _, ticket = qr.create()
        mock_server.STATE.qr_stat = "Confirmed"
        mock_server.STATE.qr_variant = "ext"
        result = qr.query(ticket)
        self.assertEqual(result["raw"]["uid"], "123456789")
        self.assertEqual(result["raw"]["token"], "game_token_from_qr")

    def test_legacy_empty_payload(self):
        qr = self._legacy()
        _, ticket = qr.create()
        mock_server.STATE.qr_stat = "Confirmed"
        mock_server.STATE.qr_variant = "none"
        result = qr.query(ticket)
        self.assertIsNone(result["raw"])

    def test_legacy_convert_and_validate(self):
        qr = self._legacy()
        cookie = qr.convert("123456789", "game_token_from_qr")
        for fragment in ("account_id=123456789", "cookie_token=ct_from_qr",
                         "ltoken=lt_from_qr", "ltuid=123456789",
                         "stoken=stoken_from_qr", "stuid=123456789",
                         "mid=mid123"):
            self.assertIn(fragment, cookie)
        runner = Runner(self.cfg, self.log)
        ok, nickname, msg = runner.validate_cookie(cookie)
        self.assertTrue(ok, msg)
        self.assertEqual(nickname, "旅行者")

    # ---------------------- 通用 ----------------------
    def test_sanitize_masks_tokens(self):
        data = {"retcode": 0, "data": {"token": "abcdefghijklmnop", "uid": "123456789"}}
        out = sanitize(data)
        self.assertNotIn("abcdefghijklmnop", str(out))
        self.assertIn("abcdef…mnop", out["data"]["token"])
        self.assertEqual(out["retcode"], 0)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()


if __name__ == "__main__":
    unittest.main()
