"""任务基类与结果模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..core.client import MiyoClient
from ..core.config import Config
from ..core.logger import AppLogger


@dataclass
class TaskResult:
    """单个子任务（一个游戏 / 一类社区任务 / 一个活动）的执行结果。"""
    task: str                       # 任务名，如 "原神签到"
    status: str                     # success / skip / warn / error
    detail: str = ""                # 人类可读结果
    extra: Dict[str, Any] = field(default_factory=dict)


class BaseTask:
    """所有任务的公共骨架：持有配置、HTTP 客户端与日志器。"""

    def __init__(self, config: Config, client: MiyoClient, log: AppLogger):
        self.config = config
        self.client = client
        self.log = log

    def run(self, account_name: str, cookie: str) -> List[TaskResult]:
        raise NotImplementedError
