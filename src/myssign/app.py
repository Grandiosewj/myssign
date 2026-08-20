"""米游社自动签到助手 - Windows 桌面 GUI（PySide6）。

功能：
- 账号管理（Cookie 粘贴、DPAPI 加密存储、有效性校验、stoken 自动续期）
- 五款游戏每日签到 + 米游币社区任务 + 活动打卡（配置驱动）
- 每日定时执行、开机自启、系统托盘常驻
- 全程本地运行，结果表格 + 滚动日志
"""

from __future__ import annotations

import os
import sys
import threading
from typing import Dict, List, Optional

from PySide6.QtCore import (QObject, QPointF, QRectF, Qt, QThread, QTimer,
                            QTime, Signal)
from PySide6.QtGui import (QAction, QCloseEvent, QColor, QFontDatabase, QIcon,
                           QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDialog,
    QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox,
    QSystemTrayIcon, QTabWidget, QTableWidget, QTableWidgetItem, QTimeEdit,
    QVBoxLayout, QWidget,
)

from . import __app_name__, __version__
from .backgrounds import paint_background
from .core.client import TaskCancelled
from .core.config import Config
from .core.logger import AppLogger
from .core.qrlogin import QrLogin, sanitize
from .core.smslogin import SmsLogin
from .runner import Runner, summarize
from .tasks.games import resource_path
from .themes import build_qss, theme_meta, theme_names, resolve_palette

# ---------------------------------------------------------------------------
# 版本更新日志（关于页展示，与 docs/CHANGELOG.md 保持一致）
# ---------------------------------------------------------------------------
CHANGELOG_TEXT = """\
v1.3.5（2026-08）
- 修复社区打卡失败(1034)：官方对打卡接口有单日调用配额，旧版每次执行
  对每个游戏各打一次卡导致配额耗尽；现每次执行仅打卡一次，收到 1034 时
  明确提示"今日可能已打卡或次数达上限"，不再连续尝试

v1.3.4（2026-08）
- 「任务所用版块」新增「全部版块」选项：浏览/点赞/分享任务自动遍历
  原神/星穹铁道/崩坏3/未定事件簿/绝区零全部讨论区执行

v1.3.3（2026-08）
- 「版块 forum_id」改为直观的「任务所用版块」下拉选择（原神/星穹铁道/崩坏3/未定事件簿/绝区零）
- 移除无实际作用的「打卡 gids」输入框（打卡已按启用游戏自动执行）

v1.3.2（2026-08）
- 顶栏改为两行布局：账号选择与登录入口一行、管理与执行一行，按钮不再重叠挤压
- 「立即执行」按钮在任务执行时原地变为红色「终止」（不再新增按钮），
  结束后自动复原，其余按钮文字不再被挤窄

v1.3.1（2026-08）
- 修复分组小标题（账号/米游币社区任务等）被裁剪只显示一半的问题
- 图标按米游姬形象重绘：白色长发（淡蓝渐变）+ 两侧长鬓发 + 蓝眼，
  右下角金色徽章内置「签」字

v1.3.0（2026-08）
- 界面布局优化：加大留白与间距，标题改为带底色胶囊，不再"卡"在色块之间
- 背景全面升级为画面级游戏场景（星空银河/山峦流云/焰火都市/霓虹夜景/花瓣月夜/晴空气泡），告别纯色感
- 全界面统一主题字体，字体与背景风格更协调
- 「关于」页新增全部版本的更新日志
- 自定义背景图滤镜调轻，图片更清晰

v1.2.0（2026-08）
- 新增账号重命名功能（凭证与执行记录随名称迁移），修复修改账号改名会遗留旧条目
- 主题升级为"配色 + 背景 + 字体"三合一：内置开源游戏风字体（得意黑）与程序化游戏背景
- 支持自定义背景图片（可选用官方壁纸）
- 应用图标重绘为米游姬风格 Q 版形象，右下角金色徽章内置「签」字

v1.1.0（2026-08）
- 新增任务「终止」按钮：先优雅取消，8 秒未停自动强杀线程并释放执行按钮
- 新增 6 套米哈游游戏风格主题（原神金/星穹蓝/崩坏3红/未定紫/绝区零暗色/米游社蓝）+ 自定义配色
- 应用图标美化（渐变 + 星光）

v1.0.4（2026-08）
- 修复打包版资源路径错误（执行成功但报 FileNotFoundError）
- 修复 GBK 控制台打印 ✓ 导致 CLI 崩溃
- 打包排除误引入的 PIL，安装包瘦身 6MB，卸载更干净

v1.0.3（2026-08）
- 新增「手机号登录」：官方短信通道取得 stoken
- 修复社区打卡（原神-酒馆/星穹-候车室/崩坏3-甲板/绝区零-咖啡馆）
- 同账号扫码凭证与手机号凭证运行时自动合并互补

v1.0.2（2026-08）
- 扫码登录迁移至官方新版通行证通道（v2 凭证），修复"扫码成功但返回失败"
- 米游币任务迁移新版接口族（apihub/api、painter/wapi、post/wapi）

v1.0.1（2026-08）
- 修复双击启动只出进程不出窗口（托盘默认值错误）
- 修复托盘「退出」只关窗口、进程残留

v1.0.0（2026-08）
- 首个版本：Windows 桌面 GUI + 安装包
- 五款游戏每日签到、米游币社区任务、活动打卡框架、每日定时、DPAPI 加密存储
"""

# ---------------------------------------------------------------------------
# 应用图标（运行时绘制：米游姬风格 Q 版头像 + 右下角"签"徽章）
# ---------------------------------------------------------------------------
def make_app_icon() -> QIcon:
    def draw(size: int) -> QPixmap:
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        s = float(size)

        # 背景：对角渐变圆角方块
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#4a8cff"))
        grad.setColorAt(0.55, QColor("#3f7bf6"))
        grad.setColorAt(1.0, QColor("#7a5cf0"))
        p.setBrush(grad)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(s * 0.02, s * 0.02, s * 0.96, s * 0.96,
                          s * 0.20, s * 0.20)

        # 呆毛（头顶，淡蓝）
        path = QPainterPath()
        path.moveTo(s * 0.50, s * 0.16)
        path.cubicTo(QPointF(s * 0.55, s * 0.05), QPointF(s * 0.62, s * 0.10),
                     QPointF(s * 0.60, s * 0.20))
        path.cubicTo(QPointF(s * 0.57, s * 0.12), QPointF(s * 0.52, s * 0.12),
                     QPointF(s * 0.50, s * 0.16))
        p.setBrush(QColor("#a8c8f0"))
        p.drawPath(path)

        # 后发（淡蓝白）+ 两侧长鬓发
        p.setBrush(QColor("#d6e7ff"))
        p.drawEllipse(QPointF(s * 0.50, s * 0.40), s * 0.34, s * 0.30)
        p.drawEllipse(QPointF(s * 0.185, s * 0.60), s * 0.075, s * 0.21)
        p.drawEllipse(QPointF(s * 0.815, s * 0.60), s * 0.075, s * 0.21)

        # 脸
        p.setBrush(QColor("#ffe9d2"))
        p.drawEllipse(QPointF(s * 0.50, s * 0.47), s * 0.30, s * 0.28)
        # 刘海（白色，带淡蓝下缘）
        p.setBrush(QColor("#f7faff"))
        p.drawEllipse(QPointF(s * 0.50, s * 0.33), s * 0.30, s * 0.13)
        p.setBrush(QColor("#cfe2ff"))
        p.drawEllipse(QPointF(s * 0.50, s * 0.395), s * 0.26, s * 0.045)

        # 眼睛（米游姬蓝眼）
        p.setBrush(QColor("#4a7fd4"))
        p.drawEllipse(QPointF(s * 0.40, s * 0.47), s * 0.048, s * 0.058)
        p.drawEllipse(QPointF(s * 0.60, s * 0.47), s * 0.048, s * 0.058)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(s * 0.415, s * 0.455), s * 0.015, s * 0.019)
        p.drawEllipse(QPointF(s * 0.615, s * 0.455), s * 0.015, s * 0.019)

        # 腮红
        p.setBrush(QColor(255, 150, 150, 120))
        p.drawEllipse(QPointF(s * 0.34, s * 0.56), s * 0.035, s * 0.022)
        p.drawEllipse(QPointF(s * 0.66, s * 0.56), s * 0.035, s * 0.022)

        # 嘴（微笑，下弧）
        pen = QPen(QColor("#c96b5a"), max(1.0, s * 0.018))
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(s * 0.455, s * 0.53, s * 0.09, s * 0.06),
                  20 * 16, 140 * 16)

        # 右下角"签"徽章
        badge = QPointF(s * 0.74, s * 0.74)
        p.setPen(QPen(QColor("white"), max(1.0, s * 0.03)))
        p.setBrush(QColor("#ffd76a"))
        p.drawEllipse(badge, s * 0.185, s * 0.185)
        font = p.font()
        font.setPixelSize(int(s * 0.20))
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#c0392b"))
        p.drawText(QRectF(badge.x() - s * 0.19, badge.y() - s * 0.19,
                          s * 0.38, s * 0.38), Qt.AlignCenter, "签")
        p.end()
        return pm
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(draw(sz))
    return icon


# ---------------------------------------------------------------------------
# 程序化背景控件（米哈游游戏风格背景图）
# ---------------------------------------------------------------------------
class BackgroundWidget(QWidget):
    """中央控件：按主题风格绘制背景（星空/山峦/焰火/花瓣/霓虹/气泡），
    支持用户自定义背景图片。"""

    def __init__(self, style: str = "bubbles",
                 palette: Optional[Dict[str, str]] = None,
                 custom_image: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.bg_style = style
        self.palette = palette or resolve_palette("mys")
        self.custom_image = custom_image

    def set_theme(self, style: str, palette: Dict[str, str],
                  custom_image: Optional[str]):
        self.bg_style = style
        self.palette = palette
        self.custom_image = custom_image
        self.update()

    def paintEvent(self, event):  # noqa: N802 - Qt 事件
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        paint_background(p, QRectF(self.rect()), self.bg_style,
                         self.palette, self.custom_image)
        p.end()


# ---------------------------------------------------------------------------
# 日志桥（跨线程信号）
# ---------------------------------------------------------------------------
class LogBridge(QObject):
    emitted = Signal(str, str)  # level, message


def make_qr_pixmap(text: str, px: int = 300) -> QPixmap:
    """把文本编码为二维码并渲染成 QPixmap（不依赖 PIL，用矩阵 + QPainter）。"""
    import math

    import qrcode
    from qrcode.constants import ERROR_CORRECT_M

    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=2)
    qr.add_data(text)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    pm = QPixmap(px, px)
    pm.fill(QColor("#ffffff"))
    p = QPainter(pm)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1f2430"))
    cell = px / n
    for y, row in enumerate(matrix):
        for x, v in enumerate(row):
            if v:
                p.drawRect(int(x * cell), int(y * cell),
                           math.ceil(cell) + 1, math.ceil(cell) + 1)
    p.end()
    return pm


# ---------------------------------------------------------------------------
# 扫码登录对话框
# ---------------------------------------------------------------------------
class QrLoginDialog(QDialog):
    """生成米游社登录二维码，轮询确认后自动换取 Cookie 并保存账号。"""

    def __init__(self, config: Config, logger: AppLogger,
                 on_saved=None, parent=None):
        super().__init__(parent)
        self.config = config
        self.logger = logger
        self.on_saved = on_saved
        self.setWindowTitle("扫码登录米游社")
        self.setFixedWidth(430)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.name_edit = QLineEdit("扫码账号")
        form.addRow("账号名称：", self.name_edit)
        layout.addLayout(form)

        self.qr_label = QLabel("二维码加载中…")
        self.qr_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.qr_label)

        self.status_label = QLabel("正在获取二维码…")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setObjectName("subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        hint = QLabel("打开手机【米游社 App】→ 底部「我的」页 → 右上角扫一扫 → 在手机上确认登录")
        hint.setObjectName("subtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.client = Runner(self.config, self.logger).build_client()
        app_id = str(self.config.advanced().get("qr_app_id", "8"))
        self.qr = QrLogin(self.client, app_id=app_id, log=self.logger)
        self.ticket = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._new_qr()

    # ------------------------------------------------------------------
    def _new_qr(self):
        try:
            url, ticket = self.qr.create()
            self.ticket = ticket
            self.qr_label.setPixmap(make_qr_pixmap(url, 300))
            self.status_label.setText("等待扫码…")
            self.timer.start(2000)
        except Exception as e:  # noqa: BLE001
            self.timer.stop()
            self.qr_label.setText("二维码获取失败")
            self.status_label.setText(f"获取失败：{e}\n请检查网络后关闭重试")

    def _tick(self):
        if self.ticket is None:
            return
        try:
            result = self.qr.query(self.ticket)
        except Exception as e:  # noqa: BLE001
            self.status_label.setText(f"网络异常：{e}，正在重试…")
            return
        stat = result.get("stat")
        if stat == "Init":
            self.status_label.setText("等待扫码…")
        elif stat == "Scanned":
            self.status_label.setText("已扫码，请在手机上点击「确认登录」")
        elif stat == "Expired":
            self.status_label.setText("二维码已过期，正在刷新…")
            self._new_qr()
        elif stat == "Confirmed":
            cookies = result.get("cookies") or {}
            if cookies:
                self.timer.stop()
                self._finish_cookies(cookies)
            else:
                self.status_label.setText("登录已确认，等待凭证下发…")
            return
        else:
            self.status_label.setText(f"未知状态：{stat}")

    def _finish_cookies(self, cookies):
        self.status_label.setText("登录确认成功，正在保存凭证…")
        try:
            cookie = QrLogin.build_web_cookie(cookies)
        except Exception as e:  # noqa: BLE001
            self.status_label.setText(f"凭证提取失败：{e}，正在重试…")
            self.timer.start(2000)
            return
        self._save_account(cookie)

    def _save_account(self, cookie: str):
        name = self.name_edit.text().strip() or "扫码账号"
        self.config.add_or_update_account(name, cookie)
        self.logger.info(f"扫码登录成功，账号「{name}」已保存")
        if self.on_saved:
            self.on_saved(name)
        QMessageBox.information(self, "登录成功",
                                f"账号「{name}」已通过扫码登录并保存，可立即开始签到。")
        self.accept()

    def _finish(self, uid: str, token: str):
        """legacy panda 流程：确认后做 GameToken 转换链。"""
        self.status_label.setText("登录确认成功，正在换取凭证…")
        try:
            cookie = self.qr.convert(uid, token)
        except Exception as e:  # noqa: BLE001
            self.status_label.setText(f"凭证换取失败：{e}，正在重试…")
            self.timer.start(2000)
            return
        self._save_account(cookie)


# ---------------------------------------------------------------------------
# 手机验证码登录对话框
# ---------------------------------------------------------------------------
class SmsLoginWorker(QThread):
    done = Signal(bool, str)  # (ok, cookie 或错误信息)

    def __init__(self, config: Config, logger: AppLogger, phone: str, code: str):
        super().__init__()
        self.config = config
        self.logger = logger
        self.phone = phone
        self.code = code

    def run(self):  # noqa: D102
        client = Runner(self.config, self.logger).build_client()
        sms = SmsLogin(client, log=self.logger)
        try:
            cookie = sms.build_cookie(self.phone, self.code)
            self.done.emit(True, cookie)
        except Exception as e:  # noqa: BLE001
            self.done.emit(False, str(e))


class SmsLoginDialog(QDialog):
    """手机验证码登录：取得 stoken 登录态（可打通米游社打卡等 App 系接口）。"""

    def __init__(self, config: Config, logger: AppLogger,
                 on_saved=None, parent=None):
        super().__init__(parent)
        self.config = config
        self.logger = logger
        self.on_saved = on_saved
        self.setWindowTitle("手机号登录米游社")
        self.setFixedWidth(440)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.name_edit = QLineEdit("手机号账号")
        form.addRow("账号名称：", self.name_edit)
        self.phone_edit = QLineEdit()
        self.phone_edit.setPlaceholderText("请输入绑定米哈游通行证的手机号")
        form.addRow("手机号：", self.phone_edit)
        code_row = QHBoxLayout()
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText("短信验证码")
        self.btn_send = QPushButton("发送验证码")
        self.btn_send.setObjectName("ghost")
        code_row.addWidget(self.code_edit, 1)
        code_row.addWidget(self.btn_send)
        form.addRow("验证码：", code_row)
        layout.addLayout(form)

        self.status_label = QLabel("短信登录取得的 stoken 可打通社区打卡等 App 接口")
        self.status_label.setObjectName("subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.btn_login = QPushButton("登录")
        layout.addWidget(self.btn_login)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.btn_send.clicked.connect(self._send_code)
        self.btn_login.clicked.connect(self._login)
        self.btn_login.setEnabled(False)
        self.code_edit.textChanged.connect(
            lambda t: self.btn_login.setEnabled(len(t.strip()) >= 4))

        self.countdown = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick_countdown)
        self.worker = None

    # ------------------------------------------------------------------
    def _client(self):
        return Runner(self.config, self.logger).build_client()

    def _send_code(self):
        phone = self.phone_edit.text().strip()
        if len(phone) != 11 or not phone.isdigit():
            QMessageBox.warning(self, "提示", "请输入 11 位手机号")
            return
        self.btn_send.setEnabled(False)
        self.status_label.setText("正在发送验证码…")
        try:
            sms = SmsLogin(self._client(), log=self.logger)
            ok, msg = sms.send_code(phone)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"网络错误: {e}"
        self.status_label.setText(msg)
        if ok:
            self.countdown = 60
            self.timer.start(1000)
        else:
            self.btn_send.setEnabled(True)

    def _tick_countdown(self):
        self.countdown -= 1
        if self.countdown <= 0:
            self.timer.stop()
            self.btn_send.setText("发送验证码")
            self.btn_send.setEnabled(True)
        else:
            self.btn_send.setText(f"重新发送({self.countdown}s)")

    def _login(self):
        phone = self.phone_edit.text().strip()
        code = self.code_edit.text().strip()
        if len(phone) != 11 or not phone.isdigit():
            QMessageBox.warning(self, "提示", "请输入 11 位手机号")
            return
        if not code.isdigit() or len(code) < 4:
            QMessageBox.warning(self, "提示", "请输入短信验证码")
            return
        self.btn_login.setEnabled(False)
        self.btn_send.setEnabled(False)
        self.status_label.setText("正在登录并换取凭证…")
        self.worker = SmsLoginWorker(self.config, self.logger, phone, code)
        self.worker.done.connect(self._on_done)
        self.worker.finished.connect(
            lambda: self.btn_login.setEnabled(True))
        self.worker.start()

    def _on_done(self, ok: bool, cookie_or_msg: str):
        if not ok:
            self.status_label.setText(f"登录失败：{cookie_or_msg}")
            self.btn_send.setEnabled(True)
            return
        name = self.name_edit.text().strip() or "手机号账号"
        self.config.add_or_update_account(name, cookie_or_msg)
        self.logger.info(f"手机号登录成功，账号「{name}」已保存（含 stoken）")
        if self.on_saved:
            self.on_saved(name)
        QMessageBox.information(
            self, "登录成功",
            f"账号「{name}」已通过手机号登录并保存。\n"
            "已取得 stoken 登录态，可自动完成米游社打卡（讨论区签到）。")
        self.accept()


# ---------------------------------------------------------------------------
# 执行线程
# ---------------------------------------------------------------------------
class RunWorker(QThread):
    log = Signal(str, str)
    progress = Signal(str)
    result = Signal(dict)
    finished_all = Signal(str, str)  # account, summary

    def __init__(self, config: Config, logger: AppLogger, account: str,
                 run_games: bool, run_bbs: bool, run_activities: bool,
                 cancel_event: threading.Event):
        super().__init__()
        self.config = config
        self.logger = logger
        self.account = account
        self.run_games = run_games
        self.run_bbs = run_bbs
        self.run_activities = run_activities
        self.cancel_event = cancel_event

    def run(self):  # noqa: D102 - QThread 入口
        runner = Runner(self.config, self.logger,
                        progress_cb=self.progress.emit,
                        cancel_event=self.cancel_event)
        try:
            results = runner.run_account(
                self.account,
                run_games=self.run_games,
                run_bbs=self.run_bbs,
                run_activities=self.run_activities,
            )
            for r in results:
                self.result.emit({
                    "task": r.task, "status": r.status, "detail": r.detail,
                })
            self.finished_all.emit(self.account, summarize(results))
        except TaskCancelled:
            self.logger.warn(f"[{self.account}] 任务已被用户终止")
            self.finished_all.emit(self.account, "已由用户终止")
        except Exception as e:  # noqa: BLE001
            self.finished_all.emit(self.account, f"执行异常: {e!r}")


class ValidateWorker(QThread):
    log = Signal(str, str)
    done = Signal(bool, str, str)  # ok, nickname, message

    def __init__(self, config: Config, logger: AppLogger, cookie: str):
        super().__init__()
        self.config = config
        self.logger = logger
        self.cookie = cookie

    def run(self):  # noqa: D102
        runner = Runner(self.config, self.logger)
        ok, nickname, msg = runner.validate_cookie(self.cookie)
        self.done.emit(ok, nickname, msg)


# ---------------------------------------------------------------------------
# 添加账号对话框
# ---------------------------------------------------------------------------
class AddAccountDialog(QDialog):
    def __init__(self, parent=None, name: str = "", cookie: str = ""):
        super().__init__(parent)
        self.setWindowTitle("添加 / 修改账号")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("例如：主账号")
        form.addRow("账号名称：", self.name_edit)

        self.cookie_edit = QPlainTextEdit(cookie)
        self.cookie_edit.setPlaceholderText(
            "在浏览器登录 www.miyoushe.com 后，按 F12 → 网络(Network) 面板，"
            "复制任意请求的 Cookie 请求头粘贴到这里\n"
            "（至少包含 cookie_token 或 stoken，其余字段可保留，程序会自动筛选）\n"
            "也可以关闭本窗口，点主界面「扫码登录」用米游社 App 扫码登录")
        form.addRow("Cookie：", self.cookie_edit)
        layout.addLayout(form)

        hint = QLabel("提示：Cookie 仅加密保存在本机，不会上传任何服务器。")
        hint.setObjectName("subtitle")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("校验并保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return self.name_edit.text().strip(), self.cookie_edit.toPlainText().strip()


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self, config: Config, logger: AppLogger, start_minimized: bool):
        super().__init__()
        self.config = config
        self.logger = logger
        self.bridge = LogBridge()
        self.logger.subscribe(self._on_log)
        self.worker: Optional[QThread] = None
        self.cancel_event: Optional[threading.Event] = None
        self._tray_hint_shown = False

        self.setWindowTitle(f"{__app_name__} v{__version__}")
        self.setWindowIcon(make_app_icon())
        self.resize(1000, 740)
        self.setMinimumSize(940, 680)
        self._build_ui()
        self._load_values()

        # 调度
        self.scheduler_timer = QTimer(self)
        self.scheduler_timer.timeout.connect(self._scheduler_tick)
        self.scheduler_timer.start(30_000)

        # 托盘
        self._build_tray()
        # 仅在「显式要求最小化启动」且「系统托盘可用」时才隐藏窗口；
        # 双击启动默认直接显示主界面（修复：进程在但无窗口的问题）。
        if start_minimized and hasattr(self, "tray"):
            QTimer.singleShot(300, self.hide)
            self.tray.showMessage(
                __app_name__, "已在后台运行，双击托盘图标打开主界面",
                QSystemTrayIcon.Information, 3000)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        central = BackgroundWidget(parent=self)
        self.central_bg = central
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(12)
        self.setCentralWidget(central)

        # 顶部：账号区（两行布局：第一行选账号+登录入口，第二行管理+执行）
        top = QGroupBox("账号")
        top_v = QVBoxLayout(top)
        top_v.setContentsMargins(8, 6, 8, 6)
        top_v.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(10)
        row1.addWidget(QLabel("当前账号："))
        self.account_combo = QComboBox()
        self.account_combo.addItem("（全部启用账号）")
        self.account_combo.setMinimumWidth(220)
        row1.addWidget(self.account_combo, 1)
        self.btn_qr = QPushButton("扫码登录")
        self.btn_sms = QPushButton("手机号登录")
        self.btn_add = QPushButton("添加账号")
        row1.addWidget(self.btn_qr)
        row1.addWidget(self.btn_sms)
        row1.addWidget(self.btn_add)
        top_v.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(10)
        self.btn_edit = QPushButton("修改")
        self.btn_edit.setObjectName("ghost")
        self.btn_rename = QPushButton("重命名")
        self.btn_rename.setObjectName("ghost")
        self.btn_delete = QPushButton("删除")
        self.btn_delete.setObjectName("danger")
        self.btn_validate = QPushButton("校验")
        self.btn_validate.setObjectName("ghost")
        self.btn_run = QPushButton("立即执行")
        self.btn_run.setToolTip("执行当前账号的全部签到任务")
        row2.addWidget(self.btn_edit)
        row2.addWidget(self.btn_rename)
        row2.addWidget(self.btn_delete)
        row2.addWidget(self.btn_validate)
        row2.addStretch(1)
        row2.addWidget(self.btn_run)
        top_v.addLayout(row2)
        root.addWidget(top)

        # 中部：选项卡
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        # ---- 选项卡 1：任务与结果
        self.task_tab = QWidget()
        task_layout = QVBoxLayout(self.task_tab)
        task_layout.setContentsMargins(4, 4, 4, 4)
        task_layout.setSpacing(12)

        games_box = QGroupBox("游戏每日签到")
        games_grid = QGridLayout(games_box)
        games_grid.setContentsMargins(8, 8, 8, 8)
        games_grid.setHorizontalSpacing(24)
        games_grid.setVerticalSpacing(10)
        self.game_checks: Dict[str, QCheckBox] = {}
        self.GAME_KEYS = ["genshin", "starrail", "honkai3", "tears", "zzz"]
        for i, key in enumerate(self.GAME_KEYS):
            cb = QCheckBox(self._game_label(key))
            cb.setChecked(True)
            self.game_checks[key] = cb
            games_grid.addWidget(cb, i // 2, i % 2)
        task_layout.addWidget(games_box)

        bbs_box = QGroupBox("米游币社区任务")
        bbs_layout = QGridLayout(bbs_box)
        bbs_layout.setContentsMargins(8, 8, 8, 8)
        bbs_layout.setHorizontalSpacing(18)
        bbs_layout.setVerticalSpacing(10)
        self.bbs_enabled = QCheckBox("启用米游币任务")
        self.bbs_sign = QCheckBox("米游社打卡")
        self.bbs_view = QCheckBox("浏览帖子")
        self.bbs_upvote = QCheckBox("点赞帖子")
        self.bbs_share = QCheckBox("分享帖子")
        for i, cb in enumerate((self.bbs_enabled, self.bbs_sign, self.bbs_view,
                                self.bbs_upvote, self.bbs_share)):
            cb.setChecked(True)
            bbs_layout.addWidget(cb, 0, i)
        bbs_layout.addWidget(QLabel("任务所用版块："), 1, 0)
        self.forum_combo = QComboBox()
        self.forum_combo.addItem("全部版块", 0)
        self.FORUMS = [("原神", 26), ("崩坏：星穹铁道", 52), ("崩坏3", 1),
                       ("未定事件簿", 37), ("绝区零", 57)]
        for fname, fid in self.FORUMS:
            self.forum_combo.addItem(fname, fid)
        bbs_layout.addWidget(self.forum_combo, 1, 1, 1, 2)
        bbs_layout.setColumnStretch(3, 1)
        task_layout.addWidget(bbs_box)

        self.result_table = QTableWidget(0, 3)
        self.result_table.setHorizontalHeaderLabels(["任务", "状态", "详情"])
        self.result_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeToContents)
        self.result_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents)
        self.result_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.Stretch)
        self.result_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.result_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.result_table.verticalHeader().setDefaultSectionSize(30)
        self.result_table.verticalHeader().setVisible(False)
        task_layout.addWidget(self.result_table, 1)
        self.tabs.addTab(self.task_tab, "任务")

        # ---- 选项卡 2：定时设置
        self.sched_tab = QWidget()
        sched_layout = QVBoxLayout(self.sched_tab)
        box = QGroupBox("每日自动执行")
        grid = QGridLayout(box)
        self.sched_enabled = QCheckBox("启用每日定时执行")
        grid.addWidget(self.sched_enabled, 0, 0, 1, 3)
        grid.addWidget(QLabel("每日执行时间："), 1, 0)
        self.time_edit = QTimeEdit(QTime(7, 30))
        self.time_edit.setDisplayFormat("HH:mm")
        grid.addWidget(self.time_edit, 1, 1)
        self.auto_start = QCheckBox("开机自动启动（登录后常驻托盘）")
        grid.addWidget(self.auto_start, 2, 0, 1, 3)
        self.minimize_tray = QCheckBox("启动时最小化到托盘")
        grid.addWidget(self.minimize_tray, 3, 0, 1, 3)
        self.close_tray = QCheckBox("关闭窗口时最小化到托盘")
        grid.addWidget(self.close_tray, 4, 0, 1, 3)
        hint = QLabel("说明：程序需保持运行（托盘常驻）才会定时执行；"
                      "也可关闭定时，仅用 Windows 任务计划调用「myssign run」命令。")
        hint.setObjectName("subtitle")
        hint.setWordWrap(True)
        sched_layout.addWidget(box)
        sched_layout.addWidget(hint)
        sched_layout.addStretch(1)
        self.tabs.addTab(self.sched_tab, "定时设置")

        # ---- 选项卡 3：日志
        self.log_tab = QWidget()
        log_layout = QVBoxLayout(self.log_tab)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(5000)
        log_layout.addWidget(self.log_view)
        self.tabs.addTab(self.log_tab, "日志")

        # ---- 选项卡 4：关于
        self.about_tab = QWidget()
        about_layout = QVBoxLayout(self.about_tab)
        about_layout.setContentsMargins(4, 4, 4, 4)
        about = QLabel(
            f"<h2>{__app_name__} v{__version__}</h2>"
            "<p>自动完成米游社游戏每日签到（原神 / 星穹铁道 / 崩坏3 / 未定事件簿 / 绝区零）、"
            "米游币社区任务打卡，并提供配置驱动的活动打卡框架。</p>"
            "<p><b>使用须知</b></p>"
            "<ul>"
            "<li>本工具仅自动领取你自己的账号应得的登录奖励，不修改游戏数据；</li>"
            "<li>自动化行为可能违反米哈游用户协议，存在账号被风控/限制的理论风险，请自行评估后使用；</li>"
            "<li>Cookie 凭证仅用 Windows DPAPI 加密保存在本机，请勿外传；</li>"
            "<li>项目仅供学习交流，接口随时可能变动，如失效请更新 games.json 中的 act_id。</li>"
            "</ul>"
            "<p style='color:#7f8c9b'>接口实现参考开源项目：gsuid_core、genshinhelper2、AutoLiver。</p>")
        about.setWordWrap(True)
        about.setAlignment(Qt.AlignTop)
        about_layout.addWidget(about)
        about_layout.addWidget(QLabel("<b>版本更新日志</b>"))
        self.changelog_view = QPlainTextEdit()
        self.changelog_view.setReadOnly(True)
        self.changelog_view.setPlainText(CHANGELOG_TEXT)
        self.changelog_view.setMinimumHeight(160)
        about_layout.addWidget(self.changelog_view, 1)
        self.tabs.addTab(self.about_tab, "关于")

        # ---- 外观主题
        self.appearance_tab = QWidget()
        ap_layout = QVBoxLayout(self.appearance_tab)
        theme_box = QGroupBox("主题（米哈游游戏风格）")
        theme_grid = QGridLayout(theme_box)
        theme_grid.addWidget(QLabel("选择主题："), 0, 0)
        self.theme_combo = QComboBox()
        for key, name in theme_names():
            self.theme_combo.addItem(name, key)
        self.theme_combo.addItem("自定义配色", "custom")
        theme_grid.addWidget(self.theme_combo, 0, 1)
        self.theme_preview = QLabel("主题预览")
        self.theme_preview.setAlignment(Qt.AlignCenter)
        self.theme_preview.setMinimumHeight(36)
        theme_grid.addWidget(self.theme_preview, 1, 0, 1, 2)
        ap_layout.addWidget(theme_box)

        custom_box = QGroupBox("自定义配色（选择「自定义配色」后生效）")
        custom_grid = QGridLayout(custom_box)
        self.custom_swatches: Dict[str, QPushButton] = {}
        self.CUSTOM_COLORS = [
            ("primary", "主色（按钮/高亮）"),
            ("bg", "窗口背景"),
            ("panel", "面板/卡片背景"),
            ("text", "文字颜色"),
        ]
        for i, (key, label) in enumerate(self.CUSTOM_COLORS):
            btn = QPushButton()
            btn.setObjectName("ghost")
            btn.setFixedWidth(120)
            btn.clicked.connect(lambda _, k=key: self._pick_custom_color(k))
            self.custom_swatches[key] = btn
            custom_grid.addWidget(QLabel(label + "："), i // 2, (i % 2) * 2)
            custom_grid.addWidget(btn, i // 2, (i % 2) * 2 + 1)
        self.btn_apply_custom = QPushButton("应用自定义配色")
        self.btn_apply_custom.clicked.connect(self._apply_custom_theme)
        custom_grid.addWidget(self.btn_apply_custom, 2, 0, 1, 4)
        self.btn_reset_custom = QPushButton("恢复默认配色")
        self.btn_reset_custom.setObjectName("ghost")
        self.btn_reset_custom.clicked.connect(self._reset_custom_theme)
        custom_grid.addWidget(self.btn_reset_custom, 3, 0, 1, 4)
        bg_box = QGroupBox("背景图（每个主题自带程序化游戏风格背景，也可自定义图片）")
        bg_layout = QHBoxLayout(bg_box)
        self.btn_bg_image = QPushButton("选择背景图片…")
        self.btn_bg_image.setObjectName("ghost")
        self.btn_bg_image.clicked.connect(self._pick_bg_image)
        self.btn_bg_clear = QPushButton("恢复主题自带背景")
        self.btn_bg_clear.setObjectName("ghost")
        self.btn_bg_clear.clicked.connect(self._clear_bg_image)
        bg_layout.addWidget(self.btn_bg_image)
        bg_layout.addWidget(self.btn_bg_clear)
        ap_layout.addWidget(bg_box)
        ap_layout.addWidget(custom_box)
        hint = QLabel("主题与自定义配色即时生效并自动保存，重启后保持。")
        hint.setObjectName("subtitle")
        ap_layout.addWidget(hint)
        ap_layout.addStretch(1)
        self.tabs.addTab(self.appearance_tab, "外观")

        # ---- 底部状态栏
        self.status = QLabel("就绪")
        root.addWidget(self.status)

        # 信号
        self.btn_qr.clicked.connect(self._qr_login)
        self.btn_sms.clicked.connect(self._sms_login)
        self.btn_add.clicked.connect(self._add_account)
        self.btn_edit.clicked.connect(self._edit_account)
        self.btn_rename.clicked.connect(self._rename_account)
        self.btn_delete.clicked.connect(self._delete_account)
        self.btn_validate.clicked.connect(self._validate_account)
        self.btn_run.clicked.connect(self._on_run_clicked)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        self.bridge.emitted.connect(self._append_log)

        for key, cb in self.game_checks.items():
            cb.toggled.connect(lambda checked, k=key: self._save_game_toggle(k, checked))
        for cb in (self.bbs_enabled, self.bbs_sign, self.bbs_view,
                   self.bbs_upvote, self.bbs_share):
            cb.toggled.connect(self._save_bbs_toggles)
        self.forum_combo.currentIndexChanged.connect(self._save_bbs_toggles)
        self.sched_enabled.toggled.connect(self._save_schedule)
        self.time_edit.timeChanged.connect(self._save_schedule)
        self.auto_start.toggled.connect(self._apply_auto_start)
        self.minimize_tray.toggled.connect(self._save_schedule)
        self.close_tray.toggled.connect(self._save_schedule)

    def _build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray_menu = self._make_tray_menu()
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _make_tray_menu(self):
        menu = QMenu()
        act_open = QAction("打开主界面", self)
        act_open.triggered.connect(self._show_window)
        act_run = QAction("立即执行全部任务", self)
        act_run.triggered.connect(self._run_now)
        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_open)
        menu.addAction(act_run)
        menu.addSeparator()
        menu.addAction(act_quit)
        return menu

    # ------------------------------------------------------------------ 值加载
    def _game_label(self, key: str) -> str:
        names = {"genshin": "原神", "starrail": "崩坏：星穹铁道",
                 "honkai3": "崩坏3", "tears": "未定事件簿", "zzz": "绝区零"}
        return names.get(key, key)

    def _load_values(self):
        self.account_combo.clear()
        self.account_combo.addItem("（全部启用账号）")
        for name in self.config.account_names():
            self.account_combo.addItem(name)

        games_cfg = self.config.games()
        for key, cb in self.game_checks.items():
            cb.blockSignals(True)
            cb.setChecked(games_cfg.get(key, True))
            cb.blockSignals(False)

        bbs = self.config.bbs_tasks()
        self.bbs_enabled.blockSignals(True)
        self.bbs_enabled.setChecked(bbs.get("enabled", True))
        self.bbs_enabled.blockSignals(False)
        for cb, k in ((self.bbs_sign, "sign"), (self.bbs_view, "view"),
                      (self.bbs_upvote, "upvote"), (self.bbs_share, "share")):
            cb.blockSignals(True)
            cb.setChecked(bbs.get(k, True))
            cb.blockSignals(False)
        self.forum_combo.blockSignals(True)
        idx = self.forum_combo.findData(int(bbs.get("forum_id", 26)))
        self.forum_combo.setCurrentIndex(max(0, idx))
        self.forum_combo.blockSignals(False)

        sched = self.config.schedule()
        for cb, k in ((self.sched_enabled, "enabled"), (self.auto_start, "auto_start"),
                      (self.minimize_tray, "minimize_to_tray"),
                      (self.close_tray, "close_to_tray")):
            cb.blockSignals(True)
            cb.setChecked(bool(sched.get(k, cb.isChecked())))
            cb.blockSignals(False)
        try:
            hh, mm = str(sched.get("daily_time", "07:30")).split(":")
            self.time_edit.setTime(QTime(int(hh), int(mm)))
        except ValueError:
            pass

        ui = self.config.ui()
        self.theme_combo.blockSignals(True)
        idx = self.theme_combo.findData(ui.get("theme", "mys"))
        self.theme_combo.setCurrentIndex(max(0, idx))
        self.theme_combo.blockSignals(False)
        self._apply_theme()

    # ------------------------------------------------------------------ 配置回写
    def _save_game_toggle(self, key: str, checked: bool):
        self.config.games()[key] = checked
        self.config.save()

    def _save_bbs_toggles(self, *_):
        bbs = self.config.bbs_tasks()
        bbs["enabled"] = self.bbs_enabled.isChecked()
        bbs["sign"] = self.bbs_sign.isChecked()
        bbs["view"] = self.bbs_view.isChecked()
        bbs["upvote"] = self.bbs_upvote.isChecked()
        bbs["share"] = self.bbs_share.isChecked()
        bbs["forum_id"] = self.forum_combo.currentData()
        self.config.save()

    def _save_schedule(self, *_):
        sched = self.config.schedule()
        sched["enabled"] = self.sched_enabled.isChecked()
        sched["daily_time"] = self.time_edit.time().toString("HH:mm")
        sched["auto_start"] = self.auto_start.isChecked()
        sched["minimize_to_tray"] = self.minimize_tray.isChecked()
        sched["close_to_tray"] = self.close_tray.isChecked()
        self.config.save()

    def _apply_auto_start(self, checked: bool):
        self._save_schedule()
        if checked:
            ok, msg = self._set_auto_start(True)
        else:
            ok, msg = self._set_auto_start(False)
        self.status.setText(msg)
        if not ok:
            self.auto_start.blockSignals(True)
            self.auto_start.setChecked(not checked)
            self.auto_start.blockSignals(False)

    @staticmethod
    def _set_auto_start(enabled: bool):
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE)
            if enabled:
                exe = sys.executable
                if getattr(sys, "frozen", False):
                    cmd = f'"{exe}" --minimized'
                else:
                    cmd = f'"{exe}" -m myssign --minimized'
                winreg.SetValueEx(key, "MysSign", 0, winreg.REG_SZ, cmd)
                return True, "已设置开机自启"
            try:
                winreg.DeleteValue(key, "MysSign")
            except FileNotFoundError:
                pass
            return True, "已取消开机自启"
        except Exception as e:  # noqa: BLE001
            return False, f"设置开机自启失败: {e}"

    # ------------------------------------------------------------------ 账号操作
    def _qr_login(self):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(self, "提示", "任务正在执行中，请稍候…")
            return
        dlg = QrLoginDialog(self.config, self.logger,
                            on_saved=self._on_qr_saved, parent=self)
        dlg.exec()

    def _sms_login(self):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.information(self, "提示", "任务正在执行中，请稍候…")
            return
        dlg = SmsLoginDialog(self.config, self.logger,
                             on_saved=self._on_qr_saved, parent=self)
        dlg.exec()

    def _on_qr_saved(self, name: str):
        self._load_values()
        idx = self.account_combo.findText(name)
        if idx >= 0:
            self.account_combo.setCurrentIndex(idx)
        self.status.setText(f"登录成功：账号「{name}」已保存")

    def _add_account(self):
        dlg = AddAccountDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        self._do_add_or_edit(dlg.values())

    def _edit_account(self):
        name = self.account_combo.currentText()
        if name == "（全部启用账号）" or not self.config.find_account(name):
            QMessageBox.information(self, "提示", "请先在列表中选择一个账号")
            return
        cookie = self.config.get_cookie(name)
        dlg = AddAccountDialog(self, name=name, cookie=cookie)
        if dlg.exec() != QDialog.Accepted:
            return
        self._do_add_or_edit(dlg.values(), original_name=name)

    def _rename_account(self):
        name = self.account_combo.currentText()
        if name == "（全部启用账号）" or not self.config.find_account(name):
            QMessageBox.information(self, "提示", "请先在列表中选择一个账号")
            return
        new_name, ok = QInputDialog.getText(
            self, "重命名账号", "新的账号名称：", text=name)
        new_name = new_name.strip()
        if not ok or not new_name:
            return
        if new_name == name:
            return
        try:
            self.config.rename_account(name, new_name)
        except ValueError as e:
            QMessageBox.warning(self, "重命名失败", str(e))
            return
        self._load_values()
        idx = self.account_combo.findText(new_name)
        if idx >= 0:
            self.account_combo.setCurrentIndex(idx)
        self.status.setText(f"账号已重命名：{name} → {new_name}")

    def _do_add_or_edit(self, values, original_name: Optional[str] = None):
        name, cookie = values
        if not name:
            QMessageBox.warning(self, "提示", "请填写账号名称")
            return
        if not cookie:
            QMessageBox.warning(self, "提示", "请粘贴 Cookie")
            return
        if original_name and original_name != name \
                and self.config.find_account(name):
            QMessageBox.warning(self, "提示", f"账号「{name}」已存在")
            return
        self._disable_actions(True)
        self.status.setText(f"正在校验账号「{name}」…")
        self.worker = ValidateWorker(self.config, self.logger, cookie)
        self.worker.done.connect(
            lambda ok, nick, msg, n=name, c=cookie, o=original_name:
            self._on_validated(n, c, ok, nick, msg, o))
        self.worker.finished.connect(lambda: self._disable_actions(False))
        self.worker.start()

    def _on_validated(self, name: str, cookie: str, ok: bool, nickname: str,
                      msg: str, original_name: Optional[str] = None):
        if ok:
            if original_name and original_name != name:
                try:
                    self.config.rename_account(original_name, name)
                except ValueError as e:
                    QMessageBox.warning(self, "重命名失败", str(e))
                    self._load_values()
                    return
            self.config.add_or_update_account(name, cookie)
            self._load_values()
            idx = self.account_combo.findText(name)
            if idx >= 0:
                self.account_combo.setCurrentIndex(idx)
            self.status.setText(f"账号「{name}」校验通过并已保存"
                                + (f"（昵称：{nickname}）" if nickname else ""))
            QMessageBox.information(self, "成功", f"账号「{name}」校验通过并已保存。")
        else:
            self.status.setText(f"校验失败：{msg}")
            QMessageBox.warning(self, "校验失败", msg)

    def _delete_account(self):
        name = self.account_combo.currentText()
        if name == "（全部启用账号）" or not self.config.find_account(name):
            QMessageBox.information(self, "提示", "请先在列表中选择一个账号")
            return
        if QMessageBox.question(self, "确认", f"确定删除账号「{name}」？") == QMessageBox.Yes:
            self.config.remove_account(name)
            self._load_values()
            self.status.setText(f"已删除账号「{name}」")

    def _validate_account(self):
        name = self.account_combo.currentText()
        if name == "（全部启用账号）" or not self.config.find_account(name):
            QMessageBox.information(self, "提示", "请先在列表中选择一个账号")
            return
        self._disable_actions(True)
        self.status.setText(f"正在校验账号「{name}」…")
        self.worker = ValidateWorker(self.config, self.logger,
                                     self.config.get_cookie(name))
        self.worker.done.connect(
            lambda ok, nick, msg, n=name: self._on_validate_only(n, ok, nick, msg))
        self.worker.finished.connect(lambda: self._disable_actions(False))
        self.worker.start()

    def _on_validate_only(self, name: str, ok: bool, nickname: str, msg: str):
        if ok:
            self.status.setText(f"账号「{name}」校验通过"
                                + (f"（昵称：{nickname}）" if nickname else ""))
        else:
            QMessageBox.warning(self, "校验失败", f"账号「{name}」：{msg}")

    # ------------------------------------------------------------------ 执行
    def _set_running_ui(self, running: bool):
        """运行态切换：立即执行 ⇄ 终止（同一按钮），其余账号按钮禁用/恢复。"""
        other_buttons = (self.btn_qr, self.btn_sms, self.btn_add, self.btn_edit,
                         self.btn_rename, self.btn_delete, self.btn_validate)
        for b in other_buttons:
            b.setDisabled(running)
        if running:
            self.btn_run.setText("终止")
            self.btn_run.setObjectName("danger")
            self.btn_run.setToolTip("终止当前正在执行的签到任务")
        else:
            self.btn_run.setText("立即执行")
            self.btn_run.setObjectName("")
            self.btn_run.setToolTip("执行当前账号的全部签到任务")
        self.btn_run.setEnabled(True)
        self.btn_run.style().unpolish(self.btn_run)
        self.btn_run.style().polish(self.btn_run)

    def _on_run_clicked(self):
        if self.worker is not None and self.worker.isRunning():
            self._stop_run()
        else:
            self._run_now()

    def _run_now(self):
        if self.worker is not None and self.worker.isRunning():
            return
        name = self.account_combo.currentText()
        accounts = ([name] if name != "（全部启用账号）" else
                    [a.get("name", "") for a in self.config.accounts
                     if a.get("name") and a.get("enabled", True)])
        if not accounts:
            QMessageBox.information(self, "提示", "没有可执行的账号，请先添加账号")
            return
        self.result_table.setRowCount(0)
        self.cancel_event = threading.Event()
        self._set_running_ui(True)
        self.status.setText("任务执行中…")
        self._run_queue = list(accounts)
        self._start_next_account()

    def _finish_run(self, message: str):
        """本轮执行结束（正常/终止）：按钮复原为「立即执行」。"""
        self._set_running_ui(False)
        self.status.setText(message)
        self.logger.info("===== 本轮全部任务结束 =====")

    def _start_next_account(self):
        if self.cancel_event is not None and self.cancel_event.is_set():
            self._finish_run("任务已终止")
            return
        if not self._run_queue:
            self._finish_run("全部账号执行完成")
            return
        name = self._run_queue.pop(0)
        self.logger.info(f"===== 开始执行账号「{name}」 =====")
        self.worker = RunWorker(
            self.config, self.logger, name,
            run_games=any(cb.isChecked() for cb in self.game_checks.values()),
            run_bbs=self.bbs_enabled.isChecked(),
            run_activities=True,
            cancel_event=self.cancel_event,
        )
        self.worker.result.connect(self._append_result)
        self.worker.finished_all.connect(self._on_account_done)
        self.worker.finished.connect(self._start_next_account)
        self.worker.start()

    def _on_account_done(self, account: str, summary: str):
        self.logger.info(f"[{account}] {summary}")
        self.status.setText(f"账号「{account}」执行完成：{summary}")

    def _stop_run(self):
        """终止当前任务：先发取消信号（优雅停止），超时后强制终止线程。"""
        if self.worker is None or not self.worker.isRunning():
            return
        self.btn_run.setEnabled(False)  # 终止过程中防重复点击
        self.status.setText("正在终止任务…")
        self.logger.warn("用户请求终止任务…")
        if self.cancel_event is not None:
            self.cancel_event.set()
        self._run_queue.clear()
        QTimer.singleShot(8000, self._force_kill_worker)

    def _force_kill_worker(self):
        """优雅停止超时后的兜底：强制终止工作线程并释放界面。"""
        if self.worker is None or not self.worker.isRunning():
            return
        self.logger.warn("任务未在 8 秒内停止，执行强制终止…")
        self.worker.terminate()
        self.worker.wait(2000)
        self._finish_run("任务已被强制终止")

    def _append_result(self, r: dict):
        row = self.result_table.rowCount()
        self.result_table.insertRow(row)
        self.result_table.setItem(row, 0, QTableWidgetItem(r["task"]))
        status_item = QTableWidgetItem(r["status"])
        colors = {"success": QColor("#27ae60"), "skip": QColor("#7f8c9b"),
                  "warn": QColor("#e67e22"), "error": QColor("#e74c3c")}
        status_item.setForeground(colors.get(r["status"], QColor("#34495e")))
        self.result_table.setItem(row, 1, status_item)
        self.result_table.setItem(row, 2, QTableWidgetItem(r["detail"]))
        self.result_table.scrollToBottom()

    def _disable_actions(self, disabled: bool):
        for b in (self.btn_qr, self.btn_sms, self.btn_add, self.btn_edit,
                  self.btn_rename, self.btn_delete, self.btn_validate,
                  self.btn_run):
            b.setDisabled(disabled)

    # ------------------------------------------------------------------ 外观主题
    def _apply_theme(self):
        ui = self.config.ui()
        theme = ui.get("theme", "mys")
        custom = ui.get("custom_palette", {}) or {}
        palette = resolve_palette(theme, custom)
        QApplication.instance().setStyleSheet(build_qss(theme, custom))
        meta = theme_meta(theme)
        custom_image = ui.get("custom_bg_image") or None
        if hasattr(self, "central_bg"):
            self.central_bg.set_theme(meta.get("bg_style", "bubbles"),
                                      palette, custom_image)
        name_map = dict(theme_names())
        title = "自定义配色" if theme == "custom" else name_map.get(theme, theme)
        self.theme_preview.setText(title)
        self.theme_preview.setStyleSheet(
            f"background:{palette['primary']}; color:#ffffff; border-radius:6px;"
            f" padding:8px; font-weight:bold;")
        self._refresh_swatches(palette)

    def _refresh_swatches(self, palette: Dict[str, str]):
        for key, btn in self.custom_swatches.items():
            color = palette.get(key, "#888888")
            btn.setText(color)
            fg = "#ffffff" if key == "primary" else "#334455"
            btn.setStyleSheet(
                f"background:{color}; color:{fg}; border:1px solid #00000022;"
                f" border-radius:4px; padding:4px;")

    def _on_theme_changed(self, *_):
        key = self.theme_combo.currentData()
        self.config.ui()["theme"] = key
        self.config.save()
        self._apply_theme()

    def _pick_custom_color(self, key: str):
        cur = self.config.ui().get("custom_palette", {}).get(key, "")
        color = QColorDialog.getColor(QColor(cur or "#3f7bf6"), self,
                                      f"选择颜色（{key}）")
        if color.isValid():
            self.config.ui().setdefault("custom_palette", {})[key] = color.name()
            self.config.save()
            self._apply_theme()

    def _apply_custom_theme(self):
        if not self.config.ui().get("custom_palette"):
            QMessageBox.information(self, "提示", "请先在上方选择自定义颜色")
            return
        self.theme_combo.blockSignals(True)
        idx = self.theme_combo.findData("custom")
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)
        self.theme_combo.blockSignals(False)
        self.config.ui()["theme"] = "custom"
        self.config.save()
        self._apply_theme()

    def _reset_custom_theme(self):
        self.config.ui()["custom_palette"] = {}
        self.config.save()
        self._apply_theme()

    def _pick_bg_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择背景图片", "", "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self.config.ui()["custom_bg_image"] = path
            self.config.save()
            self._apply_theme()

    def _clear_bg_image(self):
        self.config.ui().pop("custom_bg_image", None)
        self.config.save()
        self._apply_theme()

    # ------------------------------------------------------------------ 调度/日志/托盘
    def _scheduler_tick(self):
        from .scheduler import Scheduler
        if not hasattr(self, "_sched"):
            self._sched = Scheduler(self.config, self.logger,
                                    on_trigger=self._run_account_by_name)
        self._sched.tick()

    def _run_account_by_name(self, name: str):
        if self.worker is not None and self.worker.isRunning():
            self.logger.warn(f"上一任务仍在执行，账号「{name}」将在下一轮重试")
            return
        self.account_combo.setCurrentIndex(max(0, self.account_combo.findText(name)))
        self.result_table.setRowCount(0)
        self.cancel_event = threading.Event()
        self._set_running_ui(True)
        self._run_queue = [name]
        self._start_next_account()
        if hasattr(self, "_sched"):
            self._sched.mark_done(name)

    def _on_log(self, level: str, msg: str):
        self.bridge.emitted.emit(level, msg)

    def _append_log(self, level: str, msg: str):
        self.log_view.appendPlainText(msg)

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._show_window()

    def _show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit(self):
        self._really_quit = True
        # 等待执行线程收尾（最多 3 秒），避免退出时线程被强杀
        if self.worker is not None and self.worker.isRunning():
            self.worker.wait(3000)
        # 移除托盘图标并真正退出应用（修复：退出后进程残留）
        if hasattr(self, "tray") and self.tray is not None:
            self.tray.hide()
            self.tray = None
        self.config.save()
        QApplication.instance().quit()

    def closeEvent(self, event: QCloseEvent):
        if (hasattr(self, "tray") and self.close_tray.isChecked()
                and not getattr(self, "_really_quit", False)):
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self.tray.showMessage(__app_name__, "已最小化到托盘，双击图标可重新打开",
                                      QSystemTrayIcon.Information, 2500)
                self._tray_hint_shown = True
        else:
            self.config.save()
            event.accept()


# ---------------------------------------------------------------------------
def run_gui() -> int:
    from .core.config import config_path
    config = Config(config_path())
    logger = AppLogger()
    app = QApplication(sys.argv)

    # 加载打包的开源游戏风字体（得意黑 Smiley Sans，OFL 协议）
    font_path = resource_path(os.path.join("resources", "fonts",
                                           "SmileySans-Oblique.ttf"))
    if os.path.exists(font_path):
        QFontDatabase.addApplicationFont(font_path)

    ui = config.ui()
    app.setStyleSheet(build_qss(ui.get("theme", "mys"),
                                ui.get("custom_palette") or {}))
    app.setQuitOnLastWindowClosed(False)
    # 双击启动默认直接显示主窗口；仅当开机自启(--minimized)或用户在
    # 设置中明确勾选「启动时最小化到托盘」时才隐藏（且托盘不可用时仍显示）。
    start_minimized = "--minimized" in sys.argv or (
        config.schedule().get("minimize_to_tray", False) and "--show" not in sys.argv)
    win = MainWindow(config, logger, start_minimized)
    win.show()
    return app.exec()
