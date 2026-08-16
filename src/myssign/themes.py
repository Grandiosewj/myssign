"""主题系统：多套米哈游游戏风格配色 + 背景风格 + 字体映射 + QSS 生成。

每个主题包含：
- palette: 调色板（主色/背景/面板/文字…）
- font_family: 标题与按钮使用的字体（官方游戏字体有版权，采用开源
  「得意黑 Smiley Sans」(OFL 协议) 与系统衬线字体近似对应）
- bg_style: 程序化背景风格（星空/山峦/焰火/花瓣/霓虹/气泡），
  见 backgrounds.py；用户也可在「外观」页自定义背景图片

主题键：mys(米游社) / genshin(原神) / starrail(星穹铁道) /
honkai3(崩坏3) / tears(未定事件簿) / zzz(绝区零·暗色) / custom(自定义)。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

THEMES: Dict[str, Dict[str, Any]] = {
    "mys": {
        "name": "米游社 · 天空蓝",
        "dark": False,
        "font_family": '"Microsoft YaHei UI", "Microsoft YaHei"',
        "bg_style": "bubbles",
        "palette": {
            "primary": "#3f7bf6", "primary_hover": "#5b8ef7",
            "bg": "#f5f6fa", "panel": "#ffffff", "border": "#e2e5ec",
            "text": "#34495e", "subtext": "#7f8c9b", "input_bg": "#ffffff",
            "tab_bg": "#e8ecf5", "header_bg": "#eef1f7",
            "danger": "#e74c3c", "success": "#27ae60", "warn": "#e67e22",
            "disabled": "#b9c6e0", "disabled_text": "#f2f4f9",
            "bg_top": "#3f7bf6", "bg_bottom": "#7a5cf0",
        },
    },
    "genshin": {
        "name": "原神 · 璃月金",
        "dark": False,
        "font_family": '"STZhongsong", "SimSun", serif',
        "bg_style": "mountains",
        "palette": {
            "primary": "#d3a34c", "primary_hover": "#e0b96a",
            "bg": "#faf6ec", "panel": "#ffffff", "border": "#eadfc4",
            "text": "#4a4032", "subtext": "#8c8170", "input_bg": "#ffffff",
            "tab_bg": "#f3ecda", "header_bg": "#f6f0e0",
            "danger": "#c94f3d", "success": "#3f9b6e", "warn": "#c98a2b",
            "disabled": "#ded5bd", "disabled_text": "#f7f3e8",
            "bg_top": "#fdf6e3", "bg_bottom": "#f0e2c0",
        },
    },
    "starrail": {
        "name": "星穹铁道 · 星际蓝",
        "dark": False,
        "font_family": '"Smiley Sans", "Microsoft YaHei"',
        "bg_style": "galaxy",
        "palette": {
            "primary": "#3a5f9e", "primary_hover": "#4e76ba",
            "bg": "#eef2f9", "panel": "#ffffff", "border": "#d8e0ee",
            "text": "#2b3a55", "subtext": "#7c8aa0", "input_bg": "#ffffff",
            "tab_bg": "#e4ebf5", "header_bg": "#e9eef7",
            "danger": "#d04a3c", "success": "#2f9e68", "warn": "#c9872a",
            "disabled": "#c3cede", "disabled_text": "#eef2f8",
            "bg_top": "#27406b", "bg_bottom": "#101a2e",
        },
    },
    "honkai3": {
        "name": "崩坏3 · 绯红焰",
        "dark": False,
        "font_family": '"Smiley Sans", "Microsoft YaHei"',
        "bg_style": "flames",
        "palette": {
            "primary": "#e0533a", "primary_hover": "#ec6a52",
            "bg": "#fdf3f1", "panel": "#ffffff", "border": "#f3d7d0",
            "text": "#4a2e2e", "subtext": "#9a7b78", "input_bg": "#ffffff",
            "tab_bg": "#f8e7e2", "header_bg": "#f9ebe8",
            "danger": "#c23a2e", "success": "#3c9c6d", "warn": "#cf7f2c",
            "disabled": "#e8c8c2", "disabled_text": "#fdf0ed",
            "bg_top": "#fbc9b5", "bg_bottom": "#e0533a",
        },
    },
    "tears": {
        "name": "未定事件簿 · 蔷薇紫",
        "dark": False,
        "font_family": '"STZhongsong", "SimSun", serif',
        "bg_style": "petals",
        "palette": {
            "primary": "#8e4f9e", "primary_hover": "#a464b4",
            "bg": "#f8f2fa", "panel": "#ffffff", "border": "#e6d5ec",
            "text": "#43304d", "subtext": "#8d7a96", "input_bg": "#ffffff",
            "tab_bg": "#f0e4f4", "header_bg": "#f3e9f6",
            "danger": "#c2454f", "success": "#3f9c74", "warn": "#c1843b",
            "disabled": "#dcc9e3", "disabled_text": "#f8f0fa",
            "bg_top": "#f3e8f8", "bg_bottom": "#d9b8e8",
        },
    },
    "zzz": {
        "name": "绝区零 · 荧光夜",
        "dark": True,
        "font_family": '"Smiley Sans", "Microsoft YaHei"',
        "bg_style": "neon",
        "palette": {
            "primary": "#00d4b8", "primary_hover": "#26e3c8",
            "bg": "#101519", "panel": "#1b222a", "border": "#2c363f",
            "text": "#d8e0e7", "subtext": "#8b98a5", "input_bg": "#1b222a",
            "tab_bg": "#232c35", "header_bg": "#202932",
            "danger": "#e0564b", "success": "#2fd68f", "warn": "#e0a53e",
            "disabled": "#35404b", "disabled_text": "#56626e",
            "bg_top": "#0c1116", "bg_bottom": "#16322e",
        },
    },
}


def with_alpha(hex_color: str, alpha: float) -> str:
    """把 #RRGGBB 转成 rgba(r,g,b,a)。"""
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return hex_color
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


_QSS_TEMPLATE = """
QWidget {{ font-size: 13px; color: {text}; font-family: {font_family}; }}
QMainWindow, QDialog {{ background: transparent; }}
QGroupBox {{
    background: {panel_soft}; border: 1px solid {border}; border-radius: 8px;
    margin-top: 14px; padding: 14px 12px 12px 12px; font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin; left: 14px; padding: 2px 10px;
    background: {panel_soft}; color: {text}; border-radius: 5px;
    font-size: 13px; font-family: {font_family};
}}
QPushButton {{
    background: {primary}; color: #ffffff; border: none; border-radius: 6px;
    padding: 8px 18px; font-weight: bold; font-family: {font_family};
}}
QPushButton:hover {{ background: {primary_hover}; }}
QPushButton:pressed {{ background: {primary}; }}
QPushButton:disabled {{ background: {disabled}; color: {disabled_text}; }}
QPushButton#ghost {{
    background: {panel_soft}; color: {primary}; border: 1px solid {primary};
}}
QPushButton#ghost:hover {{ background: {tab_bg}; }}
QPushButton#danger {{ background: {danger}; }}
QPushButton#danger:hover {{ background: {primary_hover}; }}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QTimeEdit {{
    background: {input_bg}; color: {text}; border: 1px solid {border};
    border-radius: 6px; padding: 7px 8px;
    selection-background-color: {primary};
}}
QComboBox QAbstractItemView {{
    background: {panel}; color: {text}; border: 1px solid {border};
    selection-background-color: {primary}; selection-color: #ffffff;
}}
QTableWidget {{
    background: {panel_soft}; color: {text}; border: 1px solid {border};
    border-radius: 6px; gridline-color: {border};
}}
QHeaderView::section {{
    background: {header_bg}; color: {text}; border: none;
    padding: 8px 6px; font-weight: bold; font-family: {font_family};
}}
QTabWidget::pane {{ border: 1px solid {border}; background: {pane}; border-radius: 8px; }}
QTabBar::tab {{
    padding: 9px 22px; background: {tab_bg}; color: {subtext};
    border-top-left-radius: 6px; border-top-right-radius: 6px;
    font-family: {font_family}; font-weight: bold;
}}
QTabBar::tab:selected {{ background: {pane}; color: {primary}; }}
QLabel#subtitle {{ color: {subtext}; }}
QMenu {{ background: {panel}; color: {text}; border: 1px solid {border}; }}
QMenu::item:selected {{ background: {primary}; color: #ffffff; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {border}; border-radius: 5px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {primary}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {border}; border-radius: 5px; min-width: 24px; }}
QToolTip {{ background: {panel}; color: {text}; border: 1px solid {primary}; }}
"""


def theme_names() -> List[Tuple[str, str]]:
    """返回 [(主题键, 显示名)]（不含 custom，custom 由自定义配色产生）。"""
    return [(key, THEMES[key]["name"]) for key in THEMES]


def theme_meta(theme_key: str) -> Dict[str, Any]:
    return THEMES.get(theme_key, THEMES["mys"])


def resolve_palette(theme_key: str,
                    custom: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """取主题调色板；theme_key=custom 时以 custom 参数覆盖默认米游社配色。"""
    base = THEMES.get(theme_key, THEMES["mys"])
    palette = dict(base["palette"])
    if theme_key == "custom" and custom:
        for k, v in custom.items():
            if v:
                palette[k] = v
    return palette


def build_qss(theme_key: str,
              custom: Optional[Dict[str, str]] = None) -> str:
    p = resolve_palette(theme_key, custom)
    meta = THEMES.get(theme_key, THEMES["mys"])
    dark = bool(meta.get("dark", False))
    # 半透明面板：让程序化背景透出（暗色主题略深）
    p["panel_soft"] = with_alpha(p.get("panel", "#ffffff"),
                                 0.86 if dark else 0.88)
    p["pane"] = with_alpha(p.get("panel", "#ffffff"), 0.50 if dark else 0.55)
    p["font_family"] = meta.get("font_family", '"Microsoft YaHei"')
    return _QSS_TEMPLATE.format(**p)
