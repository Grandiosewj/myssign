"""PyInstaller CLI 入口（控制台版，不依赖 PySide6，供任务计划调用）。"""

import sys

from myssign.cli import main

if __name__ == "__main__":
    sys.exit(main())
