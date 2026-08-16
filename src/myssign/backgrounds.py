"""程序化背景绘制：米哈游对应游戏风格的"画面级"背景。

每种风格用多层 QPainter 元素组成完整场景（天空渐变/星云/山峦/城市剪影/
霓虹/花瓣/月光等），避免纯色感；官方美术素材有版权，故为程序化原创绘制。
用户可在「外观」页设置自定义背景图片（如官方壁纸），此时优先绘制图片。

风格：
- bubbles   米游社：蓝天 + 太阳光晕 + 白云 + 气泡 + 远山
- mountains 原神：黎明天空 + 旭日 + 层叠山峦 + 云雾 + 飞鸟
- galaxy    星穹铁道：深空 + 星云 + 星海 + 行星环 + 流星
- flames    崩坏3：绯红天幕 + 落日 + 城市剪影 + 灯火 + 火星
- petals    未定事件簿：紫色黄昏 + 圆月 + 星光 + 飘落花瓣
- neon      绝区零：暗夜都市 + 透视网格 + 天际线 + 霓虹招牌
"""

from __future__ import annotations

import math
import random
from typing import Any, Dict, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPixmap, QRadialGradient)


def _radial(p: QPainter, center: QPointF, radius: float, stops):
    """stops: [(pos0~1, QColor)]"""
    grad = QRadialGradient(center, radius)
    for pos, color in stops:
        grad.setColorAt(pos, color)
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawEllipse(center, radius, radius)


def fill_vertical_gradient(p: QPainter, rect: QRectF, top: str, bottom: str):
    grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    grad.setColorAt(0.0, QColor(top))
    grad.setColorAt(1.0, QColor(bottom))
    p.fillRect(rect, grad)


def _gradient3(p: QPainter, rect: QRectF, stops):
    """多段垂直渐变。stops: [(pos, QColor)]"""
    grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    for pos, color in stops:
        grad.setColorAt(pos, color)
    p.fillRect(rect, grad)


def _draw_stars(p: QPainter, rect: QRectF, seed: int, count: int,
                color: QColor, big_ratio: float = 0.06, glow: bool = False):
    rnd = random.Random(seed)
    for _ in range(count):
        x = rnd.uniform(0, 1)
        y = rnd.uniform(0, 0.8)
        r = rect.width() * rnd.uniform(0.0025, 0.010)
        if rnd.random() < big_ratio:
            r *= 2.4
            if glow:
                _radial(p, QPointF(rect.left() + x * rect.width(),
                                   rect.top() + y * rect.height()),
                        r * 3.2, [(0.0, QColor(color.red(), color.green(),
                                               color.blue(), 90)),
                                  (1.0, QColor(0, 0, 0, 0))])
        c = QColor(color)
        c.setAlpha(rnd.randint(140, 235))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(rect.left() + x * rect.width(),
                              rect.top() + y * rect.height()), r, r)


def _cloud(p: QPainter, cx, cy, rx, ry, alpha):
    c = QColor(255, 255, 255, alpha)
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    p.drawEllipse(QPointF(cx - rx * 0.6, cy), rx * 0.7, ry)
    p.drawEllipse(QPointF(cx + rx * 0.35, cy - ry * 0.5), rx * 0.55, ry * 1.1)
    p.drawEllipse(QPointF(cx + rx * 0.9, cy - ry * 0.2), rx * 0.5, ry * 0.9)


def _skyline(p: QPainter, rect: QRectF, base_y: float, color: QColor,
             seed: int = 5):
    rnd = random.Random(seed)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    x = rect.left()
    while x < rect.right():
        bw = rect.width() * rnd.uniform(0.03, 0.09)
        bh = rect.height() * rnd.uniform(0.08, 0.30)
        p.drawRect(QRectF(x, rect.top() + rect.height() * base_y - bh, bw, bh))
        if rnd.random() < 0.35:
            p.drawRect(QRectF(x + bw * 0.4, rect.top() + rect.height() * base_y
                              - bh - rect.height() * 0.05, bw * 0.08,
                              rect.height() * 0.05))
        x += bw + rect.width() * rnd.uniform(0.004, 0.02)
    p.fillRect(QRectF(rect.left(), rect.top() + rect.height() * base_y,
                      rect.width(), rect.height() * (1 - base_y)), color)


def draw_bubbles(p: QPainter, rect: QRectF, palette: Dict[str, str]):
    w, h = rect.width(), rect.height()
    _gradient3(p, rect, [(0.0, QColor("#3f7bf6")), (0.55, QColor("#7ab8ff")),
                         (1.0, QColor("#cfe8ff"))])
    # 太阳光晕
    _radial(p, QPointF(rect.right() - w * 0.22, rect.top() + h * 0.14),
            w * 0.5, [(0.0, QColor(255, 240, 190, 110)),
                      (1.0, QColor(255, 240, 190, 0))])
    # 远山
    for layer, (color, base, amp) in enumerate((("#8fc1e8", 0.88, 0.10),
                                                ("#5f9fd4", 0.95, 0.12))):
        path = QPainterPath()
        path.moveTo(rect.left(), rect.bottom())
        step = w / 5
        rnd = random.Random(80 + layer)
        path.lineTo(rect.left(), rect.top() + h * base)
        for i in range(6):
            px = rect.left() + i * step
            py = rect.top() + h * (base - amp * (0.4 + 0.6 * rnd.random()))
            path.quadTo(QPointF(px + step / 2, py), QPointF(px + step,
                        rect.top() + h * base))
        path.lineTo(rect.right(), rect.bottom())
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawPath(path)
    # 白云
    rnd = random.Random(12)
    for _ in range(6):
        _cloud(p, rect.left() + rnd.uniform(0.05, 0.95) * w,
               rect.top() + rnd.uniform(0.08, 0.5) * h,
               w * rnd.uniform(0.07, 0.16), h * rnd.uniform(0.02, 0.05),
               rnd.randint(70, 130))
    # 气泡
    for _ in range(16):
        r = w * rnd.uniform(0.012, 0.05)
        cx = rect.left() + rnd.uniform(0, 1) * w
        cy = rect.top() + rnd.uniform(0, 1) * h
        p.setPen(QPen(QColor(255, 255, 255, 150), max(1.0, r * 0.12)))
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawEllipse(QPointF(cx - r * 0.35, cy - r * 0.4), r * 0.18, r * 0.18)


def draw_mountains(p: QPainter, rect: QRectF, palette: Dict[str, str]):
    w, h = rect.width(), rect.height()
    _gradient3(p, rect, [(0.0, QColor("#ffd9a0")), (0.45, QColor("#f79b7e")),
                         (1.0, QColor("#6b5a9e"))])
    # 旭日
    _radial(p, QPointF(rect.left() + w * 0.76, rect.top() + h * 0.30),
            w * 0.5, [(0.0, QColor(255, 240, 200, 150)),
                      (0.4, QColor(255, 190, 120, 90)),
                      (1.0, QColor(255, 190, 120, 0))])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 236, 190))
    p.drawEllipse(QPointF(rect.left() + w * 0.76, rect.top() + h * 0.30),
                  w * 0.055, w * 0.055)
    # 层叠山峦（远→近，带云雾过渡）
    for layer, (color, base, amp, alpha) in enumerate((
            ("#b08cc0", 0.58, 0.20, 200), ("#7f6ba8", 0.72, 0.24, 235),
            ("#4f3f78", 0.90, 0.26, 255))):
        c = QColor(color)
        c.setAlpha(alpha)
        path = QPainterPath()
        path.moveTo(rect.left(), rect.bottom())
        step = w / 6
        rnd = random.Random(101 + layer)
        path.lineTo(rect.left(), rect.top() + h * base)
        for i in range(7):
            px = rect.left() + i * step
            peak = rect.top() + h * (base - amp * (0.45 + 0.55 * rnd.random()))
            path.quadTo(QPointF(px + step * 0.5, peak),
                        QPointF(px + step, rect.top() + h * base))
        path.lineTo(rect.right(), rect.bottom())
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawPath(path)
    # 云雾带
    for _ in range(8):
        _cloud(p, rect.left() + random.Random(300 + _).uniform(0, 1) * w,
               rect.top() + h * (0.55 + 0.06 * _),
               w * random.Random(301 + _).uniform(0.10, 0.22), h * 0.022,
               random.Random(302 + _).randint(60, 100))
    # 飞鸟
    pen = QPen(QColor(70, 60, 90, 170), max(1.0, w * 0.003))
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    for i, (bx, by, s) in enumerate(((0.18, 0.20, 1.0), (0.24, 0.16, 0.7),
                                     (0.15, 0.26, 0.55))):
        x, y = rect.left() + bx * w, rect.top() + by * h
        span = w * 0.014 * s
        p.drawArc(QRectF(x - span, y - span * 0.6, span * 2, span * 1.2),
                  200 * 16, 120 * 16)
        p.drawArc(QRectF(x, y - span * 0.6, span * 2, span * 1.2),
                  220 * 16, 120 * 16)


def draw_galaxy(p: QPainter, rect: QRectF, palette: Dict[str, str]):
    w, h = rect.width(), rect.height()
    _gradient3(p, rect, [(0.0, QColor("#05091c")), (0.5, QColor("#16244e")),
                         (1.0, QColor("#0d1030"))])
    # 星云
    _radial(p, QPointF(rect.left() + w * 0.25, rect.top() + h * 0.30),
            w * 0.5, [(0.0, QColor(150, 80, 220, 80)),
                      (1.0, QColor(150, 80, 220, 0))])
    _radial(p, QPointF(rect.left() + w * 0.70, rect.top() + h * 0.22),
            w * 0.55, [(0.0, QColor(70, 120, 235, 70)),
                       (1.0, QColor(70, 120, 235, 0))])
    _radial(p, QPointF(rect.left() + w * 0.48, rect.top() + h * 0.66),
            w * 0.5, [(0.0, QColor(0, 180, 190, 55)),
                      (1.0, QColor(0, 180, 190, 0))])
    # 银河光带
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor(150, 170, 240, 30))
    grad.setColorAt(0.5, QColor(210, 190, 250, 60))
    grad.setColorAt(1.0, QColor(150, 170, 240, 30))
    path = QPainterPath()
    path.moveTo(rect.left() - w * 0.2, rect.top() + h * 0.2)
    path.cubicTo(QPointF(rect.left() + w * 0.4, rect.top() - h * 0.1),
                 QPointF(rect.left() + w * 0.6, rect.top() + h * 0.9),
                 QPointF(rect.right() + w * 0.2, rect.top() + h * 0.6))
    path.lineTo(rect.right() + w * 0.2, rect.top() + h * 0.85)
    path.cubicTo(QPointF(rect.left() + w * 0.6, rect.bottom() + h * 0.15),
                 QPointF(rect.left() + w * 0.4, rect.top() + h * 0.18),
                 QPointF(rect.left() - w * 0.2, rect.top() + h * 0.45))
    path.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(grad)
    p.drawPath(path)
    # 星海
    _draw_stars(p, rect, 42, 220, QColor(255, 255, 255), glow=True)
    _draw_stars(p, rect, 43, 24, QColor(255, 220, 150), big_ratio=0.5)
    # 行星与环
    pc = QPointF(rect.left() + w * 0.80, rect.top() + h * 0.70)
    pr = w * 0.085
    _radial(p, pc, pr * 1.9, [(0.0, QColor(120, 150, 210, 70)),
                              (1.0, QColor(120, 150, 210, 0))])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#8fa8d9"))
    p.drawEllipse(pc, pr, pr)
    p.setBrush(QColor(40, 60, 110, 120))
    p.drawEllipse(QPointF(pc.x() - pr * 0.3, pc.y() - pr * 0.2),
                  pr * 0.75, pr * 0.8)
    p.save()
    p.translate(pc)
    p.rotate(-18)
    p.setPen(QPen(QColor(200, 220, 255, 160), max(1.0, pr * 0.10)))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(0, 0), pr * 1.55, pr * 0.42)
    p.restore()
    # 流星
    sx, sy = rect.left() + w * 0.12, rect.top() + h * 0.10
    ex, ey = sx + w * 0.18, sy + h * 0.10
    grad2 = QLinearGradient(QPointF(sx, sy), QPointF(ex, ey))
    grad2.setColorAt(0.0, QColor(255, 255, 255, 0))
    grad2.setColorAt(1.0, QColor(255, 255, 255, 200))
    p.setPen(QPen(grad2, max(1.0, w * 0.004), Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(sx, sy), QPointF(ex, ey))
    _radial(p, QPointF(ex, ey), w * 0.02,
            [(0.0, QColor(255, 255, 255, 190)),
             (1.0, QColor(255, 255, 255, 0))])


def draw_flames(p: QPainter, rect: QRectF, palette: Dict[str, str]):
    w, h = rect.width(), rect.height()
    _gradient3(p, rect, [(0.0, QColor("#1a060c")), (0.55, QColor("#5a1420")),
                         (1.0, QColor("#c2432a"))])
    # 落日
    _radial(p, QPointF(rect.left() + w * 0.5, rect.top() + h * 0.62),
            w * 0.55, [(0.0, QColor(255, 150, 80, 200)),
                       (0.35, QColor(255, 100, 50, 90)),
                       (1.0, QColor(255, 100, 50, 0))])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 190, 130))
    p.drawEllipse(QPointF(rect.left() + w * 0.5, rect.top() + h * 0.62),
                  w * 0.09, w * 0.09)
    # 城市剪影与灯火
    _skyline(p, rect, 0.78, QColor(18, 7, 10), seed=9)
    rnd = random.Random(31)
    p.setBrush(QColor(255, 205, 120))
    for _ in range(60):
        x = rect.left() + rnd.uniform(0.02, 0.98) * w
        y = rect.top() + h * (0.80 + rnd.uniform(0, 0.16))
        r = w * rnd.uniform(0.0015, 0.004)
        c = QColor(255, rnd.randint(180, 230), rnd.randint(100, 160),
                   rnd.randint(120, 220))
        p.setBrush(c)
        p.drawEllipse(QPointF(x, y), r, r)
    # 上升火星
    for _ in range(40):
        x = rect.left() + rnd.uniform(0, 1) * w
        y = rect.top() + h * rnd.uniform(0.35, 1.0)
        r = w * rnd.uniform(0.003, 0.012)
        c = QColor(255, rnd.randint(150, 210), rnd.randint(60, 130),
                   rnd.randint(110, 210))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(x, y), r, r)


def draw_neon(p: QPainter, rect: QRectF, palette: Dict[str, str]):
    w, h = rect.width(), rect.height()
    _gradient3(p, rect, [(0.0, QColor("#070c10")), (0.55, QColor("#0c1a1d")),
                         (1.0, QColor("#0e2a26"))])
    # 天际线
    _skyline(p, rect, 0.62, QColor(10, 15, 19), seed=17)
    # 透视网格地面
    vp = QPointF(rect.left() + w * 0.5, rect.top() + h * 0.62)
    p.setPen(QPen(QColor(0, 212, 184, 46), max(1.0, w * 0.0012)))
    n_v = 24
    for i in range(-n_v, n_v + 1):
        x = rect.left() + w * 0.5 + i * w * 0.12
        p.drawLine(QPointF(x, rect.bottom()), vp)
    for i in range(1, 10):
        t = (i / 10) ** 2.2
        y = vp.y() + (rect.bottom() - vp.y()) * t
        alpha = int(30 + 50 * t)
        p.setPen(QPen(QColor(0, 212, 184, alpha), max(1.0, w * 0.001)))
        p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
    # 霓虹招牌（外发光 + 本体）
    signs = (((0.20, 0.30, 0.16, 0.05), QColor(255, 79, 216)),
             ((0.52, 0.24, 0.18, 0.05), QColor(0, 229, 255)),
             ((0.30, 0.40, 0.14, 0.05), QColor(255, 210, 74)),
             ((0.68, 0.38, 0.15, 0.05), QColor(87, 255, 176)))
    for (sx, sy, sw, sh), color in signs:
        x, y = rect.left() + sx * w, rect.top() + sy * h
        bw, bh = sw * w, sh * h
        glow = QColor(color)
        glow.setAlpha(60)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawRoundedRect(QRectF(x - bw * 0.2, y - bh * 0.3, bw * 1.4,
                                 bh * 1.6), bh * 0.5, bh * 0.5)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x, y, bw, bh), bh * 0.35, bh * 0.35)
        p.setBrush(QColor(255, 255, 255, 90))
        p.drawRoundedRect(QRectF(x + bw * 0.12, y + bh * 0.18,
                                 bw * 0.76, bh * 0.3), bh * 0.15, bh * 0.15)
    # 星与光斑
    _draw_stars(p, rect, 77, 60, QColor(255, 255, 255), glow=True)
    glow_colors = [QColor(255, 79, 216, 60), QColor(0, 229, 255, 60),
                   QColor(255, 210, 74, 55)]
    for i, (cx, cy) in enumerate(((0.10, 0.16), (0.88, 0.12), (0.42, 0.10))):
        c = glow_colors[i % 3]
        _radial(p, QPointF(rect.left() + cx * w, rect.top() + cy * h),
                w * 0.09, [(0.0, c), (1.0, QColor(0, 0, 0, 0))])


def draw_petals(p: QPainter, rect: QRectF, palette: Dict[str, str]):
    w, h = rect.width(), rect.height()
    _gradient3(p, rect, [(0.0, QColor("#241247")), (0.5, QColor("#6a3d8f")),
                         (1.0, QColor("#d9a0c0"))])
    # 圆月
    _radial(p, QPointF(rect.left() + w * 0.72, rect.top() + h * 0.22),
            w * 0.5, [(0.0, QColor(255, 235, 245, 130)),
                      (0.5, QColor(255, 220, 235, 40)),
                      (1.0, QColor(255, 220, 235, 0))])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 240, 248))
    p.drawEllipse(QPointF(rect.left() + w * 0.72, rect.top() + h * 0.22),
                  w * 0.075, w * 0.075)
    p.setBrush(QColor(230, 205, 220, 120))
    p.drawEllipse(QPointF(rect.left() + w * 0.745, rect.top() + h * 0.195),
                  w * 0.018, w * 0.018)
    # 星光
    _draw_stars(p, rect, 55, 90, QColor(255, 255, 255))
    # 飘落花瓣
    rnd = random.Random(33)
    for _ in range(34):
        x = rect.left() + rnd.uniform(0, 1) * w
        y = rect.top() + rnd.uniform(0, 1) * h
        s = w * rnd.uniform(0.010, 0.030)
        c = QColor(rnd.randint(215, 245), rnd.randint(150, 200),
                   rnd.randint(200, 240), rnd.randint(110, 200))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.save()
        p.translate(x, y)
        p.rotate(rnd.uniform(0, 360))
        p.drawEllipse(QPointF(0, 0), s, s * 0.5)
        p.restore()
    # 底部光晕（柔光）
    _radial(p, QPointF(rect.left() + w * 0.5, rect.bottom() + h * 0.1),
            w * 0.8, [(0.0, QColor(255, 200, 230, 60)),
                      (1.0, QColor(255, 200, 230, 0))])


_PAINTERS = {
    "bubbles": draw_bubbles,
    "mountains": draw_mountains,
    "galaxy": draw_galaxy,
    "flames": draw_flames,
    "petals": draw_petals,
    "neon": draw_neon,
}


def paint_background(p: QPainter, rect: QRectF, style: str,
                     palette: Dict[str, str],
                     custom_image: Optional[str] = None):
    """绘制主题背景：优先自定义图片，否则按风格程序化绘制。"""
    if custom_image:
        pm = QPixmap(custom_image)
        if not pm.isNull():
            scaled = pm.scaled(rect.size().toSize(),
                               Qt.KeepAspectRatioByExpanding,
                               Qt.SmoothTransformation)
            src = QRectF(0, 0, scaled.width(), scaled.height())
            src.moveLeft((scaled.width() - rect.width()) / 2)
            src.moveTop((scaled.height() - rect.height()) / 2)
            p.drawPixmap(rect, scaled, src)
            overlay = QColor(palette.get("bg", "#f5f6fa"))
            overlay.setAlpha(95)  # 轻滤镜，保证文字可读又不淹没图片
            p.fillRect(rect, overlay)
            return
    painter = _PAINTERS.get(style, draw_bubbles)
    painter(p, rect, palette)


def styles() -> Dict[str, str]:
    return {"bubbles": "气泡", "mountains": "山峦", "galaxy": "星空",
            "flames": "焰火", "petals": "花瓣", "neon": "霓虹"}
