"""PyInstaller 入口脚本（避免直接打包带相对导入的 __main__.py）。"""

import sys

from myssign.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
