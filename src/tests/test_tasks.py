"""端到端测试：本地 Mock 服务器 + host_map 重写，覆盖完整任务流程。"""

import os
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

from myssign.core.config import Config  # noqa: E402
from myssign.core.logger import AppLogger  # noqa: E402
from myssign.runner import Runner  # noqa: E402
from tests import mock_server  # noqa: E402


class EndToEndTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = mock_server.start_server(0)
        cls.port = cls.server.server_address[1]
        tmp = tempfile.mkdtemp(prefix="myssign_e2e_")
        cls.cfg = Config(os.path.join(tmp, "config.json"))
        cls.cfg.add_or_update_account("测试账号", mock_server.COOKIE_OK)
        host = f"http://127.0.0.1:{cls.port}"
        cls.cfg.advanced()["host_map"] = {
            "https://api-takumi.mihoyo.com": host,
            "https://bbs-api.mihoyo.com": host,
            "https://bbs-api.miyoushe.com": host,
            "https://public-data-api.mihoyo.com": host,
            "https://passport-api.mihoyo.com": host,
        }
        cls.cfg.advanced()["random_delay"] = [0, 0]
        cls.cfg.save()
        cls.log = AppLogger("e2e_test")

    def setUp(self):
        mock_server.STATE.reset()

    def test_validate_cookie_ok(self):
        runner = Runner(self.cfg, self.log)
        ok, nickname, msg = runner.validate_cookie(mock_server.COOKIE_OK)
        self.assertTrue(ok, msg)
        self.assertEqual(nickname, "旅行者")
        self.assertNotIn("换发", msg)  # 未发生实际换发时不得误报

    def test_validate_cookie_refresh_by_stoken(self):
        stoken_only = "account_id=123456789; stoken=fakestoken; mid=abc"
        runner = Runner(self.cfg, self.log)
        ok, nickname, msg = runner.validate_cookie(stoken_only)
        self.assertTrue(ok, msg)
        self.assertEqual(nickname, "旅行者")
        self.assertIn("换发", msg)

    def test_full_run_first_time(self):
        runner = Runner(self.cfg, self.log)
        results = runner.run_account("测试账号")
        statuses = {r.task: r.status for r in results}
        for game in ("原神", "崩坏：星穹铁道", "崩坏3", "未定事件簿", "绝区零"):
            self.assertIn(f"{game}签到 (旅行者)", statuses, f"缺少 {game}")
            self.assertEqual(statuses[f"{game}签到 (旅行者)"], "success")
        # 米游币任务汇总行
        bbs = [r for r in results if r.task == "米游币社区任务"]
        self.assertEqual(len(bbs), 1)
        self.assertEqual(bbs[0].status, "success")
        self.assertIn("米游币 100→120", bbs[0].detail)

    def test_second_run_is_skip(self):
        runner = Runner(self.cfg, self.log)
        # 第一次：完成签到
        runner.run_account("测试账号")
        # 第二次：全部跳过
        results = runner.run_account("测试账号")
        statuses = {r.task: r.status for r in results}
        for game in ("原神", "崩坏：星穹铁道", "崩坏3", "未定事件簿", "绝区零"):
            self.assertEqual(statuses[f"{game}签到 (旅行者)"], "skip")
        bbs = [r for r in results if r.task == "米游币社区任务"]
        self.assertEqual(bbs[0].status, "success")  # 全部已完成后视为成功

    def test_host_map_rewrite(self):
        from myssign.core.client import MiyoClient
        client = MiyoClient(host_map={
            "https://api-takumi.mihoyo.com": f"http://127.0.0.1:{self.port}",
        }, delay_range=(0, 0))
        resp = client.get(
            "https://api-takumi.mihoyo.com/binding/api/getUserGameRolesByCookie"
            "?game_biz=hk4e_cn")
        self.assertEqual(resp["retcode"], 0)
        self.assertEqual(resp["data"]["list"][0]["nickname"], "旅行者")

    def test_resource_path_frozen(self):
        """打包后资源位于 _MEIPASS/myssign/resources，路径必须解析正确。"""
        import sys as _sys
        from unittest import mock

        from myssign.tasks.games import resource_path
        tmp = tempfile.mkdtemp(prefix="myssign_res_")
        os.makedirs(os.path.join(tmp, "myssign", "resources"))
        expect = os.path.join(tmp, "myssign", "resources", "games.json")
        with open(expect, "w", encoding="utf-8") as f:
            f.write("{}")
        with mock.patch.object(_sys, "_MEIPASS", tmp, create=True):
            self.assertEqual(resource_path(os.path.join("resources", "games.json")),
                             expect)
        # 源码运行（无 _MEIPASS）：按 __file__ 回退到 src/myssign/resources
        p = resource_path(os.path.join("resources", "games.json"))
        self.assertTrue(os.path.exists(p))
        self.assertTrue(p.endswith(os.path.join("myssign", "resources", "games.json")))

    def test_merge_same_uid_cookies(self):
        # 同 uid 的两个账号：扫码(v2 网页凭证) + 手机号(stoken)，运行时自动互补
        cfg = self.cfg
        cfg.add_or_update_account(
            "扫码A", "account_id=111111111; cookie_token_v2=ctv2; "
                     "ltoken_v2=ltv2; ltuid_v2=111111111; ltmid_v2=mid111")
        cfg.add_or_update_account(
            "手机号B", "account_id=111111111; cookie_token=ctv1; "
                      "ltoken=ltv1; stoken=stk; stuid=111111111; mid=mid111")
        runner = Runner(cfg, self.log)
        merged = runner.merge_same_uid_cookies("扫码A", cfg.get_cookie("扫码A"))
        self.assertIn("cookie_token_v2=ctv2", merged)
        self.assertIn("stoken=stk", merged)          # 从手机号账号补齐
        self.assertIn("ltoken=ltv1", merged)
        merged2 = runner.merge_same_uid_cookies("手机号B", cfg.get_cookie("手机号B"))
        self.assertIn("cookie_token_v2=ctv2", merged2)  # 从扫码账号补齐

    def test_bbs_all_forums(self):
        # 「全部版块」(forum_id=0)：遍历各游戏讨论区执行浏览/点赞/分享
        self.cfg.bbs_tasks()["forum_id"] = 0
        self.cfg.save()
        runner = Runner(self.cfg, self.log)
        results = runner.run_account("测试账号", run_games=False)
        bbs = [r for r in results if r.task == "米游币社区任务"]
        self.assertEqual(len(bbs), 1)
        self.assertEqual(bbs[0].status, "success")
        self.assertIn("米游币 100→120", bbs[0].detail)

    def test_signin_1034_single_attempt(self):
        # 打卡受频率限制(1034)时：仅尝试一次，明确告警，不连续轰炸
        mock_server.STATE.signin_1034 = True
        self.cfg.bbs_tasks()["forum_id"] = 26
        self.cfg.save()
        runner = Runner(self.cfg, self.log)
        results = runner.run_account("测试账号", run_games=False)
        self.assertEqual(mock_server.STATE.bbs_sign_attempts, 1)
        sign = [r for r in results if r.task == "打卡"]
        self.assertTrue(sign and "1034" in sign[0].detail)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()


if __name__ == "__main__":
    unittest.main()
