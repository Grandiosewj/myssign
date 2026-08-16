"""主题系统与任务取消机制测试。"""

import os
import sys
import tempfile
import threading
import unittest

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)

from myssign.core.client import MiyoClient, TaskCancelled  # noqa: E402
from myssign.core.config import Config  # noqa: E402
from myssign.core.logger import AppLogger  # noqa: E402
from myssign.runner import Runner  # noqa: E402
from myssign.themes import THEMES, build_qss, resolve_palette, theme_names  # noqa: E402
from tests import mock_server  # noqa: E402


class ThemeTest(unittest.TestCase):
    def test_theme_count(self):
        self.assertGreaterEqual(len(THEMES), 6)
        for key in ("mys", "genshin", "starrail", "honkai3", "tears", "zzz"):
            self.assertIn(key, THEMES)

    def test_theme_names_pairs(self):
        names = dict(theme_names())
        self.assertEqual(names["zzz"], "绝区零 · 荧光夜")

    def test_build_qss_contains_palette(self):
        qss = build_qss("zzz")
        self.assertIn("#00d4b8", qss)      # 主色
        self.assertIn("#2c363f", qss)      # 边框（暗色主题）
        qss2 = build_qss("mys")
        self.assertIn("#3f7bf6", qss2)

    def test_custom_palette_override(self):
        qss = build_qss("custom", {"primary": "#123456", "border": "#abcdef"})
        self.assertIn("#123456", qss)
        self.assertIn("#abcdef", qss)
        # 未自定义的字段回退到默认调色板（文字色为默认值）
        self.assertIn("#34495e", qss)

    def test_resolve_palette(self):
        p = resolve_palette("genshin")
        self.assertEqual(p["primary"], "#d3a34c")
        self.assertFalse(THEMES["zzz"]["dark"] is False)

    def test_theme_fonts_and_bg_styles(self):
        from myssign.themes import theme_meta
        self.assertIn("Smiley Sans", theme_meta("starrail")["font_family"])
        self.assertIn("SimSun", theme_meta("genshin")["font_family"])
        styles = {theme_meta(k)["bg_style"] for k in THEMES}
        self.assertIn("galaxy", styles)
        self.assertIn("neon", styles)

    def test_backgrounds_paint_smoke(self):
        # 每种程序化背景都能在离屏画布上绘制而不抛异常
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QImage, QPainter
        from myssign.backgrounds import paint_background
        from myssign.themes import resolve_palette
        for style in ("bubbles", "mountains", "galaxy", "flames",
                      "petals", "neon"):
            img = QImage(320, 200, QImage.Format_ARGB32)
            p = QPainter(img)
            p.setRenderHint(QPainter.Antialiasing)
            paint_background(p, QRectF(0, 0, 320, 200), style,
                             resolve_palette("mys"))
            p.end()
            self.assertFalse(img.isNull())


class CancelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = mock_server.start_server(0)
        cls.port = cls.server.server_address[1]
        tmp = tempfile.mkdtemp(prefix="myssign_cancel_")
        cls.cfg = Config(os.path.join(tmp, "config.json"))
        host = f"http://127.0.0.1:{cls.port}"
        cls.cfg.advanced()["host_map"] = {
            "https://api-takumi.mihoyo.com": host,
            "https://bbs-api.miyoushe.com": host,
            "https://passport-api.mihoyo.com": host,
        }
        cls.cfg.advanced()["random_delay"] = [0, 0]
        cls.cfg.add_or_update_account("测试账号", mock_server.COOKIE_OK)
        cls.cfg.save()
        cls.log = AppLogger("cancel_test")

    def test_client_raises_when_cancelled(self):
        ev = threading.Event()
        ev.set()
        client = MiyoClient(cancel_event=ev, delay_range=(0, 0))
        with self.assertRaises(TaskCancelled):
            client.get("https://api-takumi.mihoyo.com/binding/api/getUserGameRolesByCookie")

    def test_runner_raises_when_cancelled(self):
        ev = threading.Event()
        ev.set()
        runner = Runner(self.cfg, self.log, cancel_event=ev)
        with self.assertRaises(TaskCancelled):
            runner.run_account("测试账号")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()


if __name__ == "__main__":
    unittest.main()
