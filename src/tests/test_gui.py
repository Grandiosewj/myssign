"""GUI 冒烟测试（offscreen）：扫码登录对话框的完整交互流程。"""

import os
import sys
import tempfile
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from myssign.app import MainWindow, QrLoginDialog, make_qr_pixmap  # noqa: E402
from myssign.core.config import Config  # noqa: E402
from myssign.core.logger import AppLogger  # noqa: E402
from tests import mock_server  # noqa: E402

_app = QApplication.instance() or QApplication([])


class StartupWindowTest(unittest.TestCase):
    """回归测试：双击启动必须显示主窗口（进程在但无窗口的问题）。"""

    def test_default_minimize_to_tray_is_false(self):
        cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
        self.assertFalse(cfg.schedule()["minimize_to_tray"])

    def test_normal_launch_shows_window(self):
        cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
        log = AppLogger("gui_startup")
        win = MainWindow(cfg, log, start_minimized=False)
        win.show()
        self.assertTrue(win.isVisible())
        win.close()
        win.deleteLater()

    def test_no_tray_fallback_shows_window(self):
        # 即使请求最小化启动，托盘不可用（offscreen 环境）时也必须显示窗口
        cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
        log = AppLogger("gui_startup")
        win = MainWindow(cfg, log, start_minimized=True)
        win.show()
        self.assertTrue(win.isVisible())
        win.close()
        win.deleteLater()

    def test_quit_exits_application(self):
        # 托盘「退出」必须真正结束进程：调用 QApplication.quit()
        from unittest import mock
        cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
        log = AppLogger("gui_quit")
        win = MainWindow(cfg, log, start_minimized=False)
        with mock.patch.object(QApplication, "quit") as mq:
            win._quit()
            mq.assert_called_once()
        win.deleteLater()

    def test_run_button_morphs_to_stop(self):
        # 执行时「立即执行」原地变为「终止」，不新增按钮
        cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
        log = AppLogger("gui_stop")
        win = MainWindow(cfg, log, start_minimized=False)
        self.assertEqual(win.btn_run.text(), "立即执行")
        win._set_running_ui(True)
        self.assertEqual(win.btn_run.text(), "终止")
        self.assertTrue(win.btn_sms.isEnabled() is False)
        win._set_running_ui(False)
        self.assertEqual(win.btn_run.text(), "立即执行")
        self.assertTrue(win.btn_sms.isEnabled())
        # 无任务时点终止应安全返回
        win._stop_run()
        win.close()
        win.deleteLater()

    def test_theme_apply(self):
        cfg = Config(os.path.join(tempfile.mkdtemp(), "c.json"))
        cfg.ui()["theme"] = "zzz"
        cfg.save()
        log = AppLogger("gui_theme")
        win = MainWindow(cfg, log, start_minimized=False)
        win._apply_theme()
        self.assertIn("#00d4b8", QApplication.instance().styleSheet())
        win.close()
        win.deleteLater()


class QrLoginGuiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 屏蔽弹窗，避免 offscreen 阻塞
        QMessageBox.information = staticmethod(
            lambda *a, **k: QMessageBox.Ok)
        cls.server = mock_server.start_server(0)
        cls.port = cls.server.server_address[1]
        tmp = tempfile.mkdtemp(prefix="myssign_gui_")
        cls.cfg = Config(os.path.join(tmp, "config.json"))
        host = f"http://127.0.0.1:{cls.port}"
        cls.cfg.advanced()["host_map"] = {
            "https://passport-api.miyoushe.com": host,
            "https://hk4e-sdk.mihoyo.com": host,
            "https://api-takumi.mihoyo.com": host,
            "https://passport-api.mihoyo.com": host,
        }
        cls.cfg.advanced()["random_delay"] = [0, 0]
        cls.cfg.save()
        cls.log = AppLogger("gui_test")

    def setUp(self):
        mock_server.STATE.reset()

    def test_qr_pixmap_render(self):
        pm = make_qr_pixmap("https://example.com/?ticket=abc", 200)
        self.assertFalse(pm.isNull())
        self.assertEqual(pm.width(), 200)

    def test_dialog_full_flow(self):
        dlg = QrLoginDialog(self.cfg, self.log)
        # 打开对话框即生成二维码
        self.assertIsNotNone(dlg.qr_label.pixmap())
        self.assertFalse(dlg.qr_label.pixmap().isNull())
        # 模拟用户扫码确认
        mock_server.STATE.qr_stat = "Confirmed"
        dlg._tick()
        # 确认后自动保存账号（passport 流程从 Set-Cookie 取 v2 凭证）
        names = self.cfg.account_names()
        self.assertIn("扫码账号", names)
        cookie = self.cfg.get_cookie("扫码账号")
        self.assertIn("cookie_token_v2=ctv2_from_web", cookie)
        self.assertIn("ltoken_v2=ltv2_from_web", cookie)
        dlg.close()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()


if __name__ == "__main__":
    unittest.main()
