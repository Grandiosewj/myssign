"""设备指纹 (device_id / device_fp) 生成。

米哈游风控体系会把请求与"设备"绑定。签到接口要求：
- ``x-rpc-device_id``:  设备标识（uuid 即可）
- ``x-rpc-device_fp``:  由 ``public-data-api.mihoyo.com/device-fp/api/getFp``
  接口下发的设备指纹（13 位十六进制）；拿不到时用随机 13 位十六进制兜底。

device_id / device_fp 按账号持久化，保证同一账号每次请求设备一致，
避免触发"新设备登录需验证"的风控。
"""

from __future__ import annotations

import random
import string
import time
import uuid
from typing import Dict, Optional

_UA = (
    "Mozilla/5.0 (Linux; Android 13; PHK110 Build/SKQ1.221119.001; wv) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/"
    "126.0.6478.133 Mobile Safari/537.36 miHoYoBBS/2.102.1"
)

# 公开别名，供任务模块复用
UA_WEB_MYS = _UA
UA_ANDROID_APP = "okhttp/4.8.0"


def new_device_id() -> str:
    """生成一个新的设备标识（uuid4 小写，与 gsuid_core 一致）。"""
    return str(uuid.uuid4()).lower()


def random_device_fp() -> str:
    """兜底指纹：13 位随机十六进制。"""
    return "".join(random.choices(string.digits + "abcdef", k=13))


def _rand_hex(n: int) -> str:
    return "".join(random.choices("0123456789abcdef", k=n))


def _rand_id(n: int) -> str:
    return "".join(random.choices("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=n))


def _ext_fields() -> str:
    """getFp 接口要求的设备环境描述（仿真实手机，来自 gsuid_core）。"""
    import json
    rand1, rand2 = random.randint(400000, 600000), random.randint(150000, 300000)
    now_ms = int(time.time() * 1000)
    return json.dumps({
        "proxyStatus": 0, "isRoot": 1, "romCapacity": "512",
        "deviceName": "私人手机", "productName": "PHK110",
        "romRemain": "491", "hostname": "dg02-pool06-kvm82",
        "screenSize": "1264x2640", "isTablet": 0, "aaid": _rand_id(64),
        "model": "PHK110", "brand": "OnePlus", "hardware": "qcom",
        "deviceType": "OP5913L1", "devId": "REL", "serialNumber": "unknown",
        "sdCapacity": rand1, "buildTime": "1717740969000", "buildUser": "root",
        "simState": 5, "ramRemain": rand2, "appUpdateTimeDiff": now_ms,
        "deviceInfo": "OnePlus/PHK110/OP5913L1:13/SKQ1.221119.001/T.1328291_b9_41:user/release-keys",
        "vaid": _rand_id(64), "buildType": "user", "sdkVersion": "34",
        "ui_mode": "UI_MODE_TYPE_NORMAL", "isMockLocation": 0,
        "cpuType": "arm64-v8a", "isAirMode": 0, "ringMode": 1,
        "chargeStatus": 1, "manufacturer": "OnePlus", "emulatorStatus": 0,
        "appMemory": "512", "osVersion": "14", "vendor": "中国联通",
        "accelerometer": "-1.3004991x6.38764x7.19103", "sdRemain": rand2,
        "buildTags": "release-keys", "packageName": "com.mihoyo.hyperion",
        "networkType": "WiFi", "oaid": "1f1971b188c472f0", "debugStatus": 1,
        "ramCapacity": rand1, "magnetometer": "27.1084x-48.5804x-24.8758",
        "display": "PHK110_14.0.0.810(CN01)", "appInstallTimeDiff": now_ms,
        "packageVersion": "2.20.2", "gyroscope": "-0.02543317x0.005725792x0.003195791",
        "batteryStatus": 50, "hasKeyboard": 0, "board": "taro",
    })


def fetch_device_fp(client, device_id: str, timeout: int = 15) -> Optional[str]:
    """调用 getFp 接口获取真实设备指纹；失败返回 None（调用方用兜底值）。

    参数 client 为 core.client.MiyoClient 实例。
    """
    body = {
        "device_id": _rand_hex(16),
        "seed_id": str(uuid.uuid4()),
        "platform": "2",
        "seed_time": str(int(time.time() * 1000)),
        "ext_fields": _ext_fields(),
        "app_name": "bbs_cn",
        "bbs_device_id": device_id,
        "device_fp": random_device_fp(),
    }
    headers = {
        "User-Agent": _UA,
        "x-rpc-app_version": "2.102.1",
        "x-rpc-client_type": "5",
        "Referer": "https://webstatic.mihoyo.com/",
        "Origin": "https://webstatic.mihoyo.com/",
        "Content-Type": "application/json",
    }
    try:
        resp = client.request(
            "POST",
            "https://public-data-api.mihoyo.com/device-fp/api/getFp",
            json=body,
            headers=headers,
            timeout=timeout,
        )
        if isinstance(resp, Dict) and resp.get("retcode") == 0:
            data = resp.get("data") or {}
            if data.get("code") == 200 and data.get("device_fp"):
                return str(data["device_fp"])
    except Exception:
        pass
    return None


def ensure_device(account_cfg: Dict, client) -> Dict:
    """确保账号配置中存在 device_id / device_fp，并返回它们。"""
    device_id = account_cfg.get("device_id") or new_device_id()
    device_fp = account_cfg.get("device_fp") or ""
    if not device_fp:
        fp = fetch_device_fp(client, device_id)
        device_fp = fp or random_device_fp()
    account_cfg["device_id"] = device_id
    account_cfg["device_fp"] = device_fp
    return {"device_id": device_id, "device_fp": device_fp}
