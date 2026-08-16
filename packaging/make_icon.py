"""开发期工具：用 Pillow 生成应用图标。

设计（与 app.py 运行时 QPainter 版本一致）：
米游姬风格 Q 版形象（白色长发带淡蓝渐变 + 两侧长鬓发 + 淡蓝呆毛 +
蓝眼 + 腮红 + 微笑）置于对角渐变圆角方块上，右下角金色徽章内一个红色
"签"字。

官方米游姬形象有版权，这里为原创的简化 Q 版造型（同风格致敬）。
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

SIZES = [16, 24, 32, 48, 64, 128, 256]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for cand in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc",
                 r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(cand):
            return ImageFont.truetype(cand, size)
    return ImageFont.load_default()


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make(size: int) -> Image.Image:
    s = float(size)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # 背景：对角渐变圆角方块
    top, bottom = (74, 140, 255), (122, 92, 240)
    margin = max(1, int(s * 0.02))
    radius = int(s * 0.20)
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(size):
        gd.line([(0, y), (size, y)],
                fill=_lerp(top, bottom, y / max(1, size)) + (255,))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (margin, margin, size - margin, size - margin), radius=radius, fill=255)
    base.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(base)

    # 呆毛（淡蓝）
    d.polygon([(s * 0.50, s * 0.16), (s * 0.60, s * 0.05),
               (s * 0.63, s * 0.20), (s * 0.55, s * 0.13)],
              fill=(168, 200, 240, 255))

    # 后发（淡蓝白）+ 两侧长鬓发
    d.ellipse((s * 0.16, s * 0.10, s * 0.84, s * 0.70),
              fill=(214, 231, 255, 255))
    d.ellipse((s * 0.11, s * 0.40, s * 0.26, s * 0.82),
              fill=(214, 231, 255, 255))
    d.ellipse((s * 0.74, s * 0.40, s * 0.89, s * 0.82),
              fill=(214, 231, 255, 255))

    # 脸
    d.ellipse((s * 0.20, s * 0.19, s * 0.80, s * 0.75),
              fill=(255, 233, 210, 255))
    # 刘海（白色 + 淡蓝下缘）
    d.ellipse((s * 0.20, s * 0.20, s * 0.80, s * 0.46),
              fill=(247, 250, 255, 255))
    d.ellipse((s * 0.24, s * 0.35, s * 0.76, s * 0.45),
              fill=(207, 226, 255, 255))

    # 眼睛（米游姬蓝眼）+ 高光
    eye = int(s * 0.048)
    for cx in (0.40, 0.60):
        d.ellipse((s * cx - eye, s * 0.47 - int(s * 0.058),
                   s * cx + eye, s * 0.47 + int(s * 0.058)),
                  fill=(74, 127, 212, 255))
        d.ellipse((s * cx + int(s * 0.008), s * 0.455 - int(s * 0.019),
                   s * cx + int(s * 0.030), s * 0.455 + int(s * 0.013)),
                  fill=(255, 255, 255, 255))

    # 腮红
    for cx in (0.34, 0.66):
        d.ellipse((s * cx - int(s * 0.035), s * 0.56 - int(s * 0.022),
                   s * cx + int(s * 0.035), s * 0.56 + int(s * 0.022)),
                  fill=(255, 150, 150, 120))

    # 微笑（下弧）
    d.arc((s * 0.455, s * 0.53, s * 0.545, s * 0.60), 20, 160,
          fill=(201, 107, 90, 255), width=max(1, int(s * 0.02)))

    # 右下角"签"徽章
    bcx, bcy = s * 0.74, s * 0.74
    br = s * 0.185
    d.ellipse((bcx - br, bcy - br, bcx + br, bcy + br),
              fill=(255, 215, 106, 255), outline=(255, 255, 255, 255),
              width=max(2, int(s * 0.035)))
    font = _font(max(10, int(s * 0.20)))
    text = "签"
    bbox = d.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((bcx - w / 2 - bbox[0], bcy - h / 2 - bbox[1]),
           text, font=font, fill=(192, 57, 43, 255))

    img.alpha_composite(base)
    return img


def main() -> int:
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
    imgs = [make(s) for s in SIZES]
    imgs[-1].save(out, format="ICO", sizes=[(s, s) for s in SIZES],
                  append_images=imgs[:-1])
    print(f"icon saved: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
