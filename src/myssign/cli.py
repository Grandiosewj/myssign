"""命令行入口：python -m myssign run | validate | accounts

适用于无 GUI 场景（如 Windows 任务计划程序、远程脚本调用）。
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from . import __app_name__, __version__
from .core.config import Config
from .core.logger import AppLogger
from .runner import Runner, summarize


def _enabled_accounts(config: Config) -> List[str]:
    return [a.get("name", "") for a in config.accounts
            if a.get("name") and a.get("enabled", True)]


def cmd_run(args: argparse.Namespace) -> int:
    config = Config()
    log = AppLogger()
    runner = Runner(config, log)
    accounts = [args.account] if args.account else _enabled_accounts(config)
    if not accounts:
        print("没有可用账号。请先通过 GUI 添加账号，或使用 validate 命令校验 Cookie。")
        return 1
    rc = 0
    for name in accounts:
        print(f"\n===== 账号：{name} =====")
        try:
            results = runner.run_account(
                name,
                run_games=not args.no_games,
                run_bbs=not args.no_bbs,
                run_activities=not args.no_activities,
            )
        except Exception as e:  # noqa: BLE001
            print(f"执行失败: {e!r}")
            rc = 1
            continue
        for r in results:
            print(f"  [{r.status:^7}] {r.task}: {r.detail}")
        print(f"  -- {summarize(results)}")
        if any(r.status == "error" for r in results):
            rc = 1
    return rc


def cmd_validate(args: argparse.Namespace) -> int:
    config = Config()
    log = AppLogger()
    runner = Runner(config, log)
    ok, nickname, msg = runner.validate_cookie(args.cookie)
    print(f"结果: {'通过' if ok else '失败'}")
    if nickname:
        print(f"昵称: {nickname}")
    print(f"说明: {msg}")
    return 0 if ok else 1


def cmd_smscode(args: argparse.Namespace) -> int:
    """发送短信验证码（手机号登录第一步）。"""
    from .core.smslogin import SmsLogin
    config = Config()
    log = AppLogger()
    sms = SmsLogin(Runner(config, log).build_client(), log=log)
    try:
        ok, msg = sms.send_code(args.phone)
    except Exception as e:  # noqa: BLE001
        ok, msg = False, f"网络错误: {e}"
    print(f"[{'成功' if ok else '失败'}] {msg}")
    return 0 if ok else 1


def cmd_smslogin(args: argparse.Namespace) -> int:
    """验证码登录并保存账号（含 stoken，可打通社区打卡）。"""
    from .core.smslogin import SmsLogin
    from .core.qrlogin import sanitize
    config = Config()
    log = AppLogger()
    runner = Runner(config, log)
    sms = SmsLogin(runner.build_client(), log=log)
    try:
        cookie = sms.build_cookie(args.phone, args.code)
    except Exception as e:  # noqa: BLE001
        print(f"[失败] 登录失败: {e}")
        return 1
    name = args.name or "手机号账号"
    config.add_or_update_account(name, cookie)
    print(f"[成功] 账号「{name}」已保存。凭证(脱敏): {sanitize(cookie)}")
    ok, nickname, msg = runner.validate_cookie(cookie)
    print(f"[校验] {'通过' if ok else '失败'}；昵称: {nickname or '无'}；说明: {msg}")
    return 0 if ok else 1


def cmd_accounts(_: argparse.Namespace) -> int:
    config = Config()
    for a in config.accounts:
        print(f"- {a.get('name', '?')}  {'启用' if a.get('enabled', True) else '停用'}")
    return 0


def cmd_qrlogin(args: argparse.Namespace) -> int:
    """扫码登录测试/登录工具：生成二维码在浏览器中展示，轮询并转换凭证。"""
    import os
    import tempfile
    import time
    import webbrowser

    import qrcode
    import qrcode.image.svg

    from .core.qrlogin import QrLogin, QrLoginError, sanitize

    config = Config()
    log = AppLogger()
    runner = Runner(config, log)
    client = runner.build_client()
    qr = QrLogin(client, app_id=args.app_id, log=log, mode=args.mode)

    try:
        url, ticket = qr.create()
    except QrLoginError as e:
        print(f"[失败] 生成二维码失败: {e}")
        return 1
    print(f"[OK] 二维码已生成 (app_id={args.app_id})，正在浏览器中打开…")
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgImage)
    svg_path = os.path.join(tempfile.gettempdir(), "myssign_qrlogin.svg")
    img.save(svg_path)
    webbrowser.open(svg_path)
    print("请打开手机【米游社 App】→ 我的 → 右上角扫一扫，扫描浏览器中的二维码并确认登录")
    print("（二维码有效期约 3 分钟，过期会自动重新生成）")

    last_stat = ""
    last_attempt = time.time()
    while True:
        time.sleep(2)
        try:
            r = qr.query(ticket)
        except QrLoginError as e:
            print(f"[警告] {e}，继续重试…")
            continue
        stat = r.get("stat")
        if stat != last_stat:
            print(f"[状态] {stat}")
            last_stat = stat
        if stat == "Expired":
            print("[提示] 二维码已过期，重新生成…")
            try:
                url, ticket = qr.create()
                img = qrcode.make(url, image_factory=qrcode.image.svg.SvgImage)
                img.save(svg_path)
                webbrowser.open(svg_path)
                last_stat = ""
                print("新二维码已打开，请重新扫码")
            except QrLoginError as e:
                print(f"[失败] 重新生成二维码失败: {e}")
                return 1
        elif stat == "Confirmed":
            cookies = r.get("cookies") or {}
            if cookies:
                print(f"[OK] 手机端已确认登录，收到登录凭证 "
                      f"({', '.join(sorted(cookies.keys()))})，正在保存…")
                try:
                    cookie = QrLogin.build_web_cookie(cookies)
                except QrLoginError as e:
                    print(f"[失败] 凭证提取失败: {e}")
                    return 1
                name = args.name or "扫码账号"
                config.add_or_update_account(name, cookie)
                print(f"[OK] 账号「{name}」已保存。凭证(脱敏): {sanitize(cookie)}")
                ok, nickname, msg = runner.validate_cookie(cookie)
                print(f"[校验] {'通过' if ok else '失败'}；昵称: {nickname or '无'}；说明: {msg}")
                return 0 if ok else 1
            raw = r.get("raw") or {}
            uid = str(raw.get("uid", ""))
            token = str(raw.get("token", ""))
            if not uid or not token:
                print(f"[失败] 手机端已确认，但登录数据不完整: {sanitize(r)}")
                return 1
            print(f"[OK] 手机端已确认登录 (uid={uid})，正在换取凭证…")
            try:
                cookie = qr.convert(uid, token)
            except QrLoginError as e:
                print(f"[失败] 凭证换取失败: {e}")
                return 1
            name = args.name or "扫码账号"
            config.add_or_update_account(name, cookie)
            print(f"[OK] 账号「{name}」已保存。凭证(脱敏): {sanitize(cookie)}")
            ok, nickname, msg = runner.validate_cookie(cookie)
            print(f"[校验] {'通过' if ok else '失败'}；昵称: {nickname or '无'}；说明: {msg}")
            return 0 if ok else 1
        elif time.time() - last_attempt > 240:
            print("[失败] 等待扫码超时（4 分钟）")
            return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="myssign", description=f"{__app_name__} v{__version__}")
    sub = p.add_subparsers(dest="command")

    pr = sub.add_parser("run", help="立即执行全部任务")
    pr.add_argument("--account", help="仅执行指定账号（默认全部启用账号）")
    pr.add_argument("--no-games", action="store_true", help="跳过游戏签到")
    pr.add_argument("--no-bbs", action="store_true", help="跳过米游币社区任务")
    pr.add_argument("--no-activities", action="store_true", help="跳过活动打卡")
    pr.set_defaults(func=cmd_run)

    pv = sub.add_parser("validate", help="校验 Cookie 是否有效")
    pv.add_argument("cookie", help="完整 Cookie 字符串（请加引号）")
    pv.set_defaults(func=cmd_validate)

    pa = sub.add_parser("accounts", help="列出已保存账号")
    pa.set_defaults(func=cmd_accounts)

    pq = sub.add_parser("qrlogin", help="扫码登录（浏览器展示二维码，扫码后自动换取凭证）")
    pq.add_argument("--app-id", default="8", help="二维码应用标识（默认 8=星穹铁道，米游社App通用）")
    pq.add_argument("--name", default="扫码账号", help="保存的账号名称")
    pq.add_argument("--mode", default="web", choices=["web", "legacy"],
                    help="web=新版通行证扫码(推荐) legacy=旧版游戏扫码")
    pq.set_defaults(func=cmd_qrlogin)

    pc = sub.add_parser("smscode", help="手机号登录第一步：发送短信验证码")
    pc.add_argument("phone", help="绑定米哈游通行证的手机号")
    pc.set_defaults(func=cmd_smscode)

    pl = sub.add_parser("smslogin", help="手机号登录第二步：验证码登录并保存账号（含stoken）")
    pl.add_argument("phone", help="手机号")
    pl.add_argument("code", help="短信验证码")
    pl.add_argument("--name", default="手机号账号", help="保存的账号名称")
    pl.set_defaults(func=cmd_smslogin)
    return p


def _fix_console_encoding() -> None:
    """控制台输出容错：无法编码的字符（如 ✓）替换为 ?，避免 GBK 控制台崩溃。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:  # noqa: BLE001
            pass


def main(argv: Optional[List[str]] = None) -> int:
    _fix_console_encoding()
    args = build_parser().parse_args(argv)
    if not getattr(args, "func", None):
        build_parser().print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
