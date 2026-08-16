"""入口：默认启动 GUI；带 run/validate/accounts 子命令时走 CLI。"""

from __future__ import annotations

import sys


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] in (
            "run", "validate", "accounts", "qrlogin", "smscode", "smslogin"):
        from .cli import main as cli_main
        return cli_main(sys.argv[1:])
    from .app import run_gui
    return run_gui()


if __name__ == "__main__":
    sys.exit(main())
