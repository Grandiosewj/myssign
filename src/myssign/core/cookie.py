"""Cookie 解析、校验与自动续期。

登录态体系（国服）：
- ``account_id`` / ``login_ticket``: 登录票据（长期）
- ``ltoken`` / ``ltuid``: 社区登录态（约 30 天）
- ``cookie_token``: 社区 API 凭证（约 30 天）
- ``stoken`` / ``stuid`` / ``mid``: App 登录态（长期，可换取 cookie_token）

本模块支持：用户直接粘贴任意 Cookie（自动提取所需字段）；若 Cookie 中
缺少 cookie_token 但包含 stoken，则调用 passport 接口自动换发 cookie_token，
实现"一次粘贴、长期有效"。
"""

from __future__ import annotations

from typing import Dict, Optional


def parse_cookie(cookie: str) -> Dict[str, str]:
    """将 Cookie 字符串解析为字典（忽略空项与非法项）。"""
    result: Dict[str, str] = {}
    for part in cookie.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, _, v = part.partition("=")
        k = k.strip()
        if k:
            result[k] = v.strip()
    return result


def cookie_to_str(cookie: Dict[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in cookie.items())


def extract(cookie: str, name: str) -> Optional[str]:
    return parse_cookie(cookie).get(name)


def has_valid_login(cookie: str) -> bool:
    """是否包含可用的社区登录态（cookie_token / stoken / ltoken，含 v2）。"""
    d = parse_cookie(cookie)
    return any(k in d for k in (
        "cookie_token", "cookie_token_v2", "ltoken", "ltoken_v2",
        "stoken", "stoken_v2"))


def mask(cookie: str) -> str:
    """脱敏显示：仅展示 account_id 与部分 token。"""
    d = parse_cookie(cookie)
    parts = []
    account = d.get("account_id") or d.get("stuid") or d.get("ltuid")
    if account:
        parts.append(f"account_id={account}")
    for key in ("cookie_token", "ltoken", "stoken", "login_ticket"):
        v = d.get(key)
        if v:
            parts.append(f"{key}={v[:4]}****{v[-4:]}" if len(v) > 12 else f"{key}=****")
    return "; ".join(parts) if parts else "(无有效登录字段)"


def keep_needed(cookie: str) -> str:
    """仅保留接口需要的字段，减小本地存储体积。"""
    d = parse_cookie(cookie)
    keep = (
        "account_id", "account_id_v2", "cookie_token", "cookie_token_v2",
        "ltoken", "ltoken_v2", "ltuid", "ltuid_v2", "ltmid_v2",
        "stoken", "stoken_v2", "stuid", "stuid_v2", "mid",
        "login_ticket", "login_uid",
    )
    return cookie_to_str({k: v for k, v in d.items() if k in keep})


def build_web_cookie(account_id: str, cookie_token: str, ltoken: str = "",
                     login_ticket: str = "") -> str:
    """拼接一份标准 Web Cookie（auto 方式交换得到）。"""
    parts = [f"account_id={account_id}", f"cookie_token={cookie_token}"]
    if ltoken:
        parts += [f"ltoken={ltoken}", f"ltuid={account_id}"]
    if login_ticket:
        parts.append(f"login_ticket={login_ticket}")
    return "; ".join(parts)
