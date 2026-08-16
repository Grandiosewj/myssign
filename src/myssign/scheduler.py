"""每日定时调度：应用常驻时每 30 秒检查一次是否到达设定时间。"""

from __future__ import annotations

import datetime
from typing import List

from .core.config import Config
from .core.logger import AppLogger


class Scheduler:
    def __init__(self, config: Config, log: AppLogger,
                 on_trigger=None, on_after_run=None):
        """
        on_trigger(account_name): 到达执行时间时回调（在 GUI 线程中触发执行）。
        on_after_run(account_name): 执行完成回调。
        """
        self.config = config
        self.log = log
        self.on_trigger = on_trigger
        self.on_after_run = on_after_run
        self._running: set = set()

    def due_accounts(self) -> List[str]:
        """返回当前时刻已到期、今日尚未执行的账号。"""
        cfg = self.config.schedule()
        if not cfg.get("enabled", True):
            return []
        now = datetime.datetime.now()
        try:
            hh, mm = str(cfg.get("daily_time", "07:30")).split(":")
            target = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
        except ValueError:
            return []
        if now < target:
            return []
        today = now.date().isoformat()
        due = []
        for acc in self.config.accounts:
            name = acc.get("name", "")
            if not acc.get("enabled", True) or not name:
                continue
            if self.config.last_run(name) != today and name not in self._running:
                due.append(name)
        return due

    def tick(self) -> None:
        """GUI 定时器回调。"""
        for name in self.due_accounts():
            self.log.info(f"到达每日执行时间，开始执行账号「{name}」的任务…")
            self._running.add(name)
            if self.on_trigger:
                self.on_trigger(name)

    def mark_done(self, account: str) -> None:
        self._running.discard(account)
        if self.on_after_run:
            self.on_after_run(account)
