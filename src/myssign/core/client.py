"""HTTP 客户端：主机映射、随机延迟、重试与统一异常。

设计要点：
- ``host_map`` 支持把任意上游主机重写到其它地址（测试 mock、代理场景），
  这是端到端测试与调试的统一入口。
- 每次请求前按配置插入随机延迟（0~N 秒），降低"机械操作"风控命中率。
- 网络异常自动重试；响应统一解析为 JSON dict。
"""

from __future__ import annotations

import json
import random
import threading
import time
from typing import Any, Dict, List, Optional

import requests


class ClientError(Exception):
    """网络层错误（连接失败 / 超时 / 非 JSON 响应）。"""


class TaskCancelled(Exception):
    """任务被用户终止（区别于普通网络错误，向上一层抛出）。"""


class MiyoClient:
    def __init__(
        self,
        timeout: int = 15,
        retries: int = 2,
        host_map: Optional[Dict[str, str]] = None,
        delay_range: tuple = (0, 0),
        log=None,
        cancel_event: Optional[threading.Event] = None,
    ):
        self.timeout = timeout
        self.retries = retries
        self.host_map = host_map or {}
        self.delay_range = delay_range
        self.log = log
        self.cancel_event = cancel_event
        self.session = requests.Session()

    # ------------------------------------------------------------------
    def _rewrite(self, url: str) -> str:
        for prefix, target in self.host_map.items():
            if url.startswith(prefix):
                return target + url[len(prefix):]
        return url

    def _check_cancelled(self) -> None:
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise TaskCancelled("任务已被用户终止")

    def _sleep_random(self) -> None:
        lo, hi = self.delay_range
        if hi > 0:
            time.sleep(random.uniform(lo, hi))

    def _log(self, msg: str) -> None:
        if self.log is not None:
            self.log(msg)

    # ------------------------------------------------------------------
    def request(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        cookies: Optional[Dict[str, str]] = None,
        timeout: Optional[int] = None,
        allow_retry: bool = True,
    ) -> Dict[str, Any]:
        """发起请求并返回 JSON dict（丢弃响应 Cookie）。"""
        data, _ = self.request_raw(
            method, url, params=params, json_body=json_body, headers=headers,
            cookies=cookies, timeout=timeout, allow_retry=allow_retry)
        return data

    def request_raw(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        cookies: Optional[Dict[str, str]] = None,
        timeout: Optional[int] = None,
        allow_retry: bool = True,
    ) -> tuple:
        """发起请求并返回 (JSON dict, 响应 Cookie dict)。

        扫码登录等流程需要从响应头 Set-Cookie 中提取登录凭证。
        网络错误按 retries 重试后仍失败则抛 ClientError。
        """
        url = self._rewrite(url)
        self._check_cancelled()
        self._sleep_random()
        last_exc: Optional[Exception] = None
        attempts = self.retries + 1 if allow_retry else 1
        for attempt in range(1, attempts + 1):
            self._check_cancelled()
            try:
                resp = self.session.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    headers=headers,
                    cookies=cookies,
                    timeout=timeout or self.timeout,
                )
                if resp.status_code >= 400:
                    raise ClientError(f"HTTP {resp.status_code}: {resp.url}")
                try:
                    data = resp.json()
                except ValueError as e:
                    raise ClientError(f"响应不是 JSON: {resp.text[:200]}") from e
                return data, dict(resp.cookies)
            except (requests.RequestException, ClientError) as e:
                last_exc = e
                if attempt < attempts:
                    self._log(f"请求失败({attempt}/{attempts}) {e}，2 秒后重试…")
                    time.sleep(2)
        raise ClientError(f"请求最终失败: {last_exc}")

    def get(self, url: str, **kwargs) -> Dict[str, Any]:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> Dict[str, Any]:
        return self.request("POST", url, **kwargs)


# ---------------------------------------------------------------------------
def retcode(resp: Dict[str, Any]) -> int:
    """统一取响应码：retcode > code > 0。"""
    if "retcode" in resp:
        return int(resp["retcode"])
    if "code" in resp:
        return int(resp["code"])
    return 0


def message(resp: Dict[str, Any], default: str = "") -> str:
    msg = resp.get("message") or resp.get("msg") or default
    return str(msg)


def data_of(resp: Dict[str, Any]) -> Any:
    return resp.get("data")


def is_ok(resp: Dict[str, Any]) -> bool:
    return retcode(resp) == 0
