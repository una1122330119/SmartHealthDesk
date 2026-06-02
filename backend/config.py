from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()


def _get_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


HUAWEICLOUD_SDK_AK = os.getenv("HUAWEICLOUD_SDK_AK", "").strip()
HUAWEICLOUD_SDK_SK = os.getenv("HUAWEICLOUD_SDK_SK", "").strip()
HUAWEICLOUD_PROJECT_ID = os.getenv("HUAWEICLOUD_PROJECT_ID", "").strip()

HUAWEI_REGION_ID = os.getenv("HUAWEI_REGION_ID", "cn-north-4").strip()
HUAWEI_IOTDA_ENDPOINT = os.getenv(
    "HUAWEI_IOTDA_ENDPOINT",
    "https://iotda.cn-north-4.myhuaweicloud.com",
).strip()

HUAWEI_DEVICE_ID = os.getenv("HUAWEI_DEVICE_ID", "").strip()
HUAWEI_SERVICE_ID = os.getenv("HUAWEI_SERVICE_ID", "HealthDesk").strip()
HUAWEI_USE_DERIVED_AUTH = _get_bool("HUAWEI_USE_DERIVED_AUTH", True)
USE_MOCK_SHADOW = _get_bool("USE_MOCK_SHADOW", False)

CORS_ALLOW_ORIGINS = os.getenv("CORS_ALLOW_ORIGINS", "*").strip()
