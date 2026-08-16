"""活动打卡框架：配置驱动的通用活动任务。

米游社的活动（话题打卡、版本活动、网页活动）接口各不相同且频繁更换，
因此本模块提供 JSON 配置驱动的通用执行器：

- ``resources/activities.json`` 中每个活动声明 url / method / 参数模板 /
  请求头 / DS 类型 / 占位符；
- 占位符 ``{date}``（今日日期）在执行时替换；
- 每个活动可配置"视为已完成的 retcode"（如 -5003 已签到）。

内置示例为"停用"状态，避免对已结束活动发起无效请求；用户按文档添加
新活动即可，无需改代码。
"""

from __future__ import annotations

import datetime
import json
import os
import sys
from typing import Any, Dict, List, Optional

from ..core import ds
from ..core.client import MiyoClient, TaskCancelled, data_of, message, retcode
from ..core.config import Config
from ..core.device import UA_ANDROID_APP, UA_WEB_MYS
from ..core.logger import AppLogger
from .base import BaseTask, TaskResult
from .games import resource_path

_DS_BUILDERS = {
    "none": lambda body, params: None,
    "web_lk2": lambda body, params: ds.ds_web_lk2(),
    "web_new": lambda body, params: ds.ds_web_new(q=_qs(params), body=body),
    "android": lambda body, params: ds.ds_android(),
    "android_new": lambda body, params: ds.ds_android_new(body),
    "os": lambda body, params: ds.ds_os(),
}


def _qs(params: Optional[Dict[str, Any]]) -> str:
    if not params:
        return ""
    return "&".join(f"{k}={v}" for k, v in params.items())


def load_activity_defs() -> List[Dict[str, Any]]:
    """加载活动定义；文件缺失/损坏时返回空列表（不阻塞主流程）。"""
    path = resource_path(os.path.join("resources", "activities.json"))
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return raw.get("activities", [])
    except (OSError, ValueError):
        return []


class ActivityTask(BaseTask):
    name = "活动打卡"

    def __init__(self, config: Config, client: MiyoClient, log: AppLogger,
                 activity_defs: Optional[List[Dict[str, Any]]] = None):
        super().__init__(config, client, log)
        try:
            self.defs = (activity_defs if activity_defs is not None
                         else load_activity_defs())
        except Exception:  # noqa: BLE001 - 资源问题不得中断主流程
            self.log.warn(f"[{self.name}] 活动定义加载失败，本轮跳过")
            self.defs = []

    # ------------------------------------------------------------------
    @staticmethod
    def _substitute(template: Any) -> Any:
        """递归替换占位符。当前支持 {date}。"""
        if isinstance(template, str):
            return template.replace("{date}", datetime.date.today().isoformat())
        if isinstance(template, list):
            return [ActivityTask._substitute(x) for x in template]
        if isinstance(template, dict):
            return {k: ActivityTask._substitute(v) for k, v in template.items()}
        return template

    def run(self, account_name: str, cookie: str) -> List[TaskResult]:
        results: List[TaskResult] = []
        for act in self.defs:
            if not act.get("enabled", False):
                continue
            aid = act.get("id", "?")
            name = act.get("name", aid)
            try:
                url = self._substitute(act["url"])
                method = str(act.get("method", "GET")).upper()
                params = self._substitute(act.get("params") or None)
                body = self._substitute(act.get("body") or None)
                ds_mode = act.get("ds", "none")
                builder = _DS_BUILDERS.get(ds_mode, _DS_BUILDERS["none"])
                ds_value = builder(body, params)

                headers: Dict[str, str] = {
                    "User-Agent": UA_ANDROID_APP if "android" in ds_mode else UA_WEB_MYS,
                }
                headers.update(act.get("headers", {}) or {})
                if ds_value:
                    headers["DS"] = ds_value

                resp = self.client.request(
                    method, url, params=params, json_body=body,
                    headers=headers, cookies={"Cookie": cookie},
                    allow_retry=False,
                )
                rc = retcode(resp)
                ok_codes = set(act.get("ok_retcodes", [0]))
                if rc in ok_codes:
                    results.append(TaskResult(name, "success",
                                              message(resp, "完成")))
                else:
                    detail = f"retcode={rc} {message(resp)}"
                    results.append(TaskResult(name, "warn", detail))
                    self.log.warn(f"[{account_name}] 活动「{name}」: {detail}")
            except TaskCancelled:
                raise
            except Exception as e:  # noqa: BLE001
                results.append(TaskResult(name, "error", f"异常: {e!r}"))
        return results
