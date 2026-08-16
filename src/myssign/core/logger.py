"""日志：同时输出到 GUI（订阅者回调）、控制台与滚动文件。"""

from __future__ import annotations

import logging
import logging.handlers
import os
from typing import Callable, List

from .config import app_data_dir

_level_map = {"debug": logging.DEBUG, "info": logging.INFO, "warn": logging.WARNING,
              "error": logging.ERROR}


class AppLogger:
    def __init__(self, name: str = "myssign"):
        self.logger = logging.getLogger(name)
        if not self.logger.handlers:
            self.logger.setLevel(logging.DEBUG)
            fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s",
                                    datefmt="%H:%M:%S")
            try:
                fh = logging.handlers.RotatingFileHandler(
                    os.path.join(app_data_dir(), "myssign.log"),
                    maxBytes=512 * 1024, backupCount=3, encoding="utf-8")
                fh.setFormatter(fmt)
                self.logger.addHandler(fh)
            except Exception:
                pass
            ch = logging.StreamHandler()
            ch.setFormatter(fmt)
            self.logger.addHandler(ch)
        self.subscribers: List[Callable[[str, str], None]] = []

    def subscribe(self, fn: Callable[[str, str], None]) -> None:
        """fn(level, message)"""
        self.subscribers.append(fn)

    def _emit(self, level: str, msg: str) -> None:
        getattr(self.logger, level)(msg)
        for fn in list(self.subscribers):
            try:
                fn(level, msg)
            except Exception:
                pass

    def debug(self, msg: str) -> None:
        self._emit("debug", msg)

    def info(self, msg: str) -> None:
        self._emit("info", msg)

    def warn(self, msg: str) -> None:
        self._emit("warning", msg)

    def error(self, msg: str) -> None:
        self._emit("error", msg)
