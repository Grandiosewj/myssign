"""核心模块单元测试（DS 签名 / Cookie / 配置加密）。"""

import json
import os
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

from myssign.core import ds  # noqa: E402
from myssign.core.cookie import (  # noqa: E402
    build_web_cookie, cookie_to_str, extract, has_valid_login,
    keep_needed, mask, parse_cookie,
)
from myssign.core.config import Config, _decrypt_cookie, _encrypt_cookie  # noqa: E402


class TestDS(unittest.TestCase):
    def test_format(self):
        value = ds.ds_web_lk2()
        t, r, c = value.split(",")
        self.assertEqual(len(t), 10)
        self.assertEqual(len(r), 6)
        self.assertEqual(len(c), 32)

    def test_known_value(self):
        # 固定 t/r 验证 md5 拼接格式：salt=yBh10ikxtLPoIhgwgPZSv5dmfaOTSJ6a&t=1700000000&r=abcdef
        import hashlib
        expect = hashlib.md5(
            b"salt=yBh10ikxtLPoIhgwgPZSv5dmfaOTSJ6a&t=1700000000&r=abcdef"
        ).hexdigest()
        orig_time = ds.time.time
        orig_sample = ds.random.sample
        ds.time.time = lambda: 1700000000
        ds.random.sample = lambda seq, n: list("abcdef")
        try:
            self.assertEqual(ds.ds_web_lk2(), f"1700000000,abcdef,{expect}")
        finally:
            ds.time.time = orig_time
            ds.random.sample = orig_sample

    def test_android_new_body(self):
        # 带 body 的新式 DS 格式
        value = ds.ds_android_new({"gids": "2"})
        t, r, c = value.split(",")
        self.assertTrue(100001 <= int(r) <= 200000)
        self.assertEqual(len(c), 32)


class TestCookie(unittest.TestCase):
    COOKIE = ("account_id=123456789; cookie_token=abcdefgh12345678; "
              "ltoken=ltokenxxxxyyyy; ltuid=123456789; login_ticket=ticket123; "
              "mid=abc; stuid=123456789; stoken=stokenxxxx")

    def test_parse_and_extract(self):
        d = parse_cookie(self.COOKIE)
        self.assertEqual(d["account_id"], "123456789")
        self.assertEqual(extract(self.COOKIE, "cookie_token"), "abcdefgh12345678")
        self.assertIsNone(extract(self.COOKIE, "not_exists"))

    def test_has_valid_login(self):
        self.assertTrue(has_valid_login(self.COOKIE))
        self.assertFalse(has_valid_login("account_id=1; login_ticket=x"))

    def test_keep_needed(self):
        kept = keep_needed(self.COOKIE)
        d = parse_cookie(kept)
        self.assertIn("cookie_token", d)
        self.assertIn("stoken", d)
        self.assertEqual(len(kept.split(";")), 8)

    def test_mask(self):
        m = mask(self.COOKIE)
        self.assertIn("account_id=123456789", m)
        self.assertNotIn("abcdefgh12345678", m)

    def test_build_web_cookie(self):
        c = build_web_cookie("123", "ct", ltoken="lt", login_ticket="tk")
        self.assertIn("account_id=123", c)
        self.assertIn("cookie_token=ct", c)


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="myssign_test_")
        self.path = os.path.join(self.tmp, "config.json")
        self.cfg = Config(self.path)

    def test_cookie_encrypt_roundtrip(self):
        cookie = "account_id=1; cookie_token=secret"
        stored = _encrypt_cookie(cookie)
        self.assertNotIn("secret", stored)
        self.assertEqual(_decrypt_cookie(stored), cookie)

    def test_add_account_and_get(self):
        self.cfg.add_or_update_account("主账号", "account_id=1; cookie_token=abc")
        saved = json.load(open(self.path, encoding="utf-8"))
        self.assertEqual(saved["accounts"][0]["name"], "主账号")
        self.assertNotIn("cookie_token=abc", json.dumps(saved))
        self.assertEqual(self.cfg.get_cookie("主账号"), "account_id=1; cookie_token=abc")

    def test_remove_account(self):
        self.cfg.add_or_update_account("a1", "account_id=1; cookie_token=x")
        self.cfg.add_or_update_account("a2", "account_id=2; cookie_token=y")
        self.cfg.remove_account("a1")
        self.assertEqual(self.cfg.account_names(), ["a2"])

    def test_rename_account(self):
        self.cfg.add_or_update_account("旧名字", "account_id=1; cookie_token=x")
        self.cfg.set_last_run("旧名字", "2026-08-01")
        self.cfg.rename_account("旧名字", "新名字")
        self.assertEqual(self.cfg.account_names(), ["新名字"])
        # 凭证保留
        self.assertEqual(self.cfg.get_cookie("新名字"),
                         "account_id=1; cookie_token=x")
        # last_run 随名称迁移
        self.assertEqual(self.cfg.last_run("新名字"), "2026-08-01")
        self.assertEqual(self.cfg.last_run("旧名字"), "")
        # 重名冲突
        self.cfg.add_or_update_account("另一个", "account_id=3; cookie_token=z")
        with self.assertRaises(ValueError):
            self.cfg.rename_account("新名字", "另一个")
        # 不存在
        with self.assertRaises(KeyError):
            self.cfg.rename_account("不存在", "x")

    def test_merge_defaults(self):
        self.cfg.data["bbs_tasks"]["forum_id"] = 52
        self.cfg.save()
        cfg2 = Config(self.path)
        self.assertEqual(cfg2.bbs_tasks()["forum_id"], 52)
        self.assertEqual(cfg2.schedule()["daily_time"], "07:30")

    def test_last_run(self):
        self.assertEqual(self.cfg.last_run("a"), "")
        self.cfg.set_last_run("a", "2025-06-01")
        self.assertEqual(self.cfg.last_run("a"), "2025-06-01")


if __name__ == "__main__":
    unittest.main()
