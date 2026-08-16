"""米游社 / 米哈游 BBS 接口的 DS 动态签名生成。

DS 是米哈游 Web / 移动端接口的风控签名头，格式为 ``"{t},{r},{md5}"``，
其中 t 为秒级时间戳、r 为随机串（或随机数）、md5 部分由固定盐 + 请求
上下文拼接后计算。盐值随客户端类型与接口世代不同而变化。

盐值来源（开源实现交叉验证）：
- LK2 / K2         : gsuid_core (米游社 Web 客户端, app_version 2.102.1)
- n0KjuIr...       : 旧版 Android 客户端（米游币任务用）
- t0qEgfub...      : Android 客户端带请求体版本（米游社打卡 signIn 用）
- YVEIkz...        : genshinhelper2 旧版 Web（bbs_sign_reward 时代）
- xV8v4Qu...       : Web 带请求体版本（旧 record 接口）
- 6cqshh5d...      : 国际服 OS 客户端
"""

from __future__ import annotations

import hashlib
import json
import random
import string
import time
from typing import Any, Dict, Optional

# ---------------------------------------------------------------------------
# 盐值常量
# ---------------------------------------------------------------------------
SALT_WEB_LK2 = "yBh10ikxtLPoIhgwgPZSv5dmfaOTSJ6a"      # 米游社 Web, 旧式(无 body)
SALT_WEB_K2 = "lX8m5VO5at5JG7hR8hzqFwzyL5aB1tYo"       # 米游社 Web, 旧式(无 body)
SALT_WEB_YVEI = "YVEIkzDFNHLeKXLxzqCA9TzxCpWwbIbk"     # 旧版 Web (bbs_sign_reward)
SALT_ANDROID = "n0KjuIrKgLHh08LWSCYP0WXlVXaYvV64"      # Android 客户端, 旧式
SALT_ANDROID_NEW = "t0qEgfub6cvueAPgR5m9aQWWVciEer7v"  # Android 客户端, 带 body
SALT_WEB_NEW = "xV8v4Qu54lUKrEYFZkJhB8cuOh9Asafs"      # Web, 带 body(record 系)
SALT_OS = "6cqshh5dhw73bzxn20oexa9k516chk7s"           # 国际服 (HoYoLAB)
SALT_APP_QVU = "QVu5OdwEWxkq9ygpYBgDprR5tI471HWQ"      # 米游社 App 2.81.1 (DS1, 扫码登录用)


def md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def _ds_old(salt: str, charset: str = string.ascii_lowercase + string.digits) -> str:
    """旧式 DS：不包含 body/query，r 为 6 位随机字符。"""
    t = str(int(time.time()))
    r = "".join(random.sample(charset, 6))
    c = md5(f"salt={salt}&t={t}&r={r}")
    return f"{t},{r},{c}"


def _ds_new(salt: str, q: str = "", b: Optional[Dict[str, Any]] = None) -> str:
    """新式 DS：包含 body/query，r 为 [100001, 200000] 内的随机数。

    body 的序列化必须与上游一致（Python ``json.dumps`` 默认分隔符含空格），
    与 genshinhelper2 / gsuid_core 的实现在字节层面完全一致。
    """
    t = str(int(time.time()))
    r = str(random.randint(100001, 200000))
    br = json.dumps(b) if b else ""
    c = md5(f"salt={salt}&t={t}&r={r}&b={br}&q={q}")
    return f"{t},{r},{c}"


def ds_web_lk2() -> str:
    """米游社 Web 接口（luna 签到等）使用的 DS，盐 LK2。"""
    return _ds_old(SALT_WEB_LK2)


def ds_web_k2() -> str:
    """米游社 Web 接口备用 DS，盐 K2。"""
    return _ds_old(SALT_WEB_K2)


def ds_web_yvei() -> str:
    """旧版 Web 接口（bbs_sign_reward 时代）DS。"""
    return _ds_old(SALT_WEB_YVEI)


def ds_android() -> str:
    """Android 客户端旧式 DS（米游币任务查询类接口）。"""
    return _ds_old(SALT_ANDROID)


def ds_android_new(body: Optional[Dict[str, Any]] = None) -> str:
    """Android 客户端带 body 的 DS（米游社打卡 signIn 等）。"""
    return _ds_new(SALT_ANDROID_NEW, b=body)


def ds_web_new(q: str = "", body: Optional[Dict[str, Any]] = None) -> str:
    """Web 带 body 的 DS（record 系接口）。"""
    return _ds_new(SALT_WEB_NEW, q=q, b=body)


def ds_os() -> str:
    """国际服 (HoYoLAB) DS，字符集为大小写字母。"""
    return _ds_old(SALT_OS, charset=string.ascii_letters)


def ds_app_qvu() -> str:
    """米游社 App 客户端 (2.81.1) 旧式 DS（扫码登录/令牌接口用）。"""
    return _ds_old(SALT_APP_QVU)
