from __future__ import annotations

import json
from typing import Any, Dict, Tuple

import config


DEFAULT_HEALTH_DATA: Dict[str, Any] = {
    "temperature": 0.0,
    "humidity": 0.0,
    "light_value": 0,
    "light_status": "unknown",
    "pir": 0,
    "person_detected": False,
    "is_sitting": False,
    "pose_detected": False,
    "posture_status": "unknown",
    "head_down": False,
    "head_down_seconds": 0,
    "face_detected": False,
    "eyes_closed": False,
    "closed_eye_seconds": 0.0,
    "eye_status": "unknown",
    "blink_count": 0,
    "sitting_seconds": 0,
    "sitting_minutes": 0,
    "fan_state": 0,
    "led_state": 0,
    "buzzer_state": 0,
    "alert_count": 0,
    "risk_level": "normal",
    "health_status": "normal",
    "health_advice": "暂无建议。",
    "advice_source": "unknown",
    "voice_queued": False,
}

MOCK_HEALTH_DATA: Dict[str, Any] = {
    "temperature": 26.7,
    "humidity": 58,
    "light_value": 25,
    "light_status": "dark",
    "pir": 1,
    "person_detected": True,
    "is_sitting": True,
    "pose_detected": True,
    "posture_status": "normal",
    "head_down": False,
    "head_down_seconds": 0,
    "face_detected": True,
    "eyes_closed": False,
    "closed_eye_seconds": 0.0,
    "eye_status": "normal",
    "blink_count": 0,
    "sitting_seconds": 10,
    "sitting_minutes": 0,
    "fan_state": 0,
    "led_state": 0,
    "buzzer_state": 0,
    "alert_count": 0,
    "risk_level": "normal",
    "health_status": "normal",
    "health_advice": "当前状态良好，请继续保持健康坐姿。",
    "advice_source": "fallback",
    "voice_queued": False,
}


class HuaweiShadowClient:
    def __init__(self) -> None:
        self.service_id = config.HUAWEI_SERVICE_ID
        self.device_id = config.HUAWEI_DEVICE_ID
        if not config.USE_MOCK_SHADOW:
            self._check_config()
        self.client = None

    def get_latest_health_data(self) -> Dict[str, Any]:
        if config.USE_MOCK_SHADOW:
            return {
                "success": True,
                "source": "mock",
                "device_id": self.device_id or "mock_device",
                "service_id": self.service_id,
                "updated_at": "",
                "data": dict(MOCK_HEALTH_DATA),
            }

        raw = self.show_device_shadow_raw()
        properties, event_time = self.extract_reported_properties(raw)
        data = self.normalize_properties(properties)

        return {
            "success": True,
            "source": "huawei_shadow",
            "device_id": raw.get("device_id", self.device_id),
            "service_id": self.service_id,
            "updated_at": event_time,
            "data": data,
        }

    def show_device_shadow_raw(self) -> Dict[str, Any]:
        self._ensure_client()
        from huaweicloudsdkiotda.v5 import ShowDeviceShadowRequest

        request = ShowDeviceShadowRequest()
        request.device_id = self.device_id

        response = self.client.show_device_shadow(request)
        return self._sdk_response_to_dict(response)

    def extract_reported_properties(self, raw: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
        shadows = raw.get("shadow") or raw.get("shadows") or []
        if not isinstance(shadows, list):
            return {}, ""

        selected = None
        for item in shadows:
            if isinstance(item, dict) and item.get("service_id") == self.service_id:
                selected = item
                break

        if selected is None and shadows and isinstance(shadows[0], dict):
            selected = shadows[0]

        if not selected:
            return {}, ""

        reported = selected.get("reported") or {}
        if not isinstance(reported, dict):
            return {}, ""

        properties = reported.get("properties") or {}
        event_time = reported.get("event_time") or ""

        if not isinstance(properties, dict):
            properties = {}

        return properties, event_time

    def normalize_properties(self, properties: Dict[str, Any]) -> Dict[str, Any]:
        data = dict(DEFAULT_HEALTH_DATA)

        for key in data.keys():
            if key in properties:
                data[key] = properties[key]

        data["temperature"] = self._to_float(data.get("temperature"), 0.0)
        data["humidity"] = self._to_float(data.get("humidity"), 0.0)
        data["closed_eye_seconds"] = self._to_float(data.get("closed_eye_seconds"), 0.0)

        for key in [
            "pir", "light_value", "head_down_seconds", "sitting_seconds", "sitting_minutes",
            "fan_state", "led_state", "buzzer_state", "alert_count", "blink_count"
        ]:
            data[key] = self._to_int(data.get(key), 0)

        for key in [
            "person_detected", "is_sitting", "pose_detected", "head_down",
            "face_detected", "eyes_closed", "voice_queued"
        ]:
            data[key] = self._to_bool(data.get(key))

        for key in [
            "posture_status", "eye_status", "light_status", "risk_level", "health_status",
            "health_advice", "advice_source"
        ]:
            data[key] = str(data.get(key, ""))

        return data

    def _ensure_client(self) -> None:
        if self.client is not None:
            return

        from huaweicloudsdkcore.auth.credentials import BasicCredentials
        from huaweicloudsdkcore.auth.credentials import DerivedCredentials
        from huaweicloudsdkcore.region.region import Region as CoreRegion
        from huaweicloudsdkiotda.v5 import IoTDAClient

        credentials = BasicCredentials(
            config.HUAWEICLOUD_SDK_AK,
            config.HUAWEICLOUD_SDK_SK,
            config.HUAWEICLOUD_PROJECT_ID,
        )

        if config.HUAWEI_USE_DERIVED_AUTH:
            credentials = credentials.with_derived_predicate(
                DerivedCredentials.get_default_derived_predicate()
            )

        region = CoreRegion(
            id=config.HUAWEI_REGION_ID,
            endpoint=config.HUAWEI_IOTDA_ENDPOINT,
        )

        self.client = (
            IoTDAClient.new_builder()
            .with_credentials(credentials)
            .with_region(region)
            .build()
        )

    def _sdk_response_to_dict(self, response: Any) -> Dict[str, Any]:
        if response is None:
            return {}

        if hasattr(response, "to_json_object"):
            obj = response.to_json_object()
            if isinstance(obj, dict):
                return obj

        if hasattr(response, "to_str"):
            text = response.to_str()
            return json.loads(text)

        if hasattr(response, "__dict__"):
            return self._clean_sdk_dict(response.__dict__)

        return json.loads(str(response))

    def _clean_sdk_dict(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            result = {}
            for key, value in obj.items():
                if isinstance(key, str) and key.startswith("_"):
                    key = key[1:]
                result[key] = self._clean_sdk_dict(value)
            return result

        if isinstance(obj, list):
            return [self._clean_sdk_dict(item) for item in obj]

        if hasattr(obj, "__dict__"):
            return self._clean_sdk_dict(obj.__dict__)

        return obj

    def _check_config(self) -> None:
        missing = []
        if not config.HUAWEICLOUD_SDK_AK:
            missing.append("HUAWEICLOUD_SDK_AK")
        if not config.HUAWEICLOUD_SDK_SK:
            missing.append("HUAWEICLOUD_SDK_SK")
        if not config.HUAWEICLOUD_PROJECT_ID:
            missing.append("HUAWEICLOUD_PROJECT_ID")
        if not config.HUAWEI_IOTDA_ENDPOINT:
            missing.append("HUAWEI_IOTDA_ENDPOINT")
        if not config.HUAWEI_DEVICE_ID:
            missing.append("HUAWEI_DEVICE_ID")
        if not config.HUAWEI_SERVICE_ID:
            missing.append("HUAWEI_SERVICE_ID")
        if missing:
            raise ValueError(f"后端配置缺失：{missing}")

    def _to_float(self, value: Any, default: float) -> float:
        try:
            return float(value)
        except Exception:
            return default

    def _to_int(self, value: Any, default: int) -> int:
        try:
            return int(value)
        except Exception:
            return default

    def _to_bool(self, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "yes", "y"}
        return bool(value)


_CLIENT = None


def get_shadow_client() -> HuaweiShadowClient:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = HuaweiShadowClient()
    return _CLIENT
