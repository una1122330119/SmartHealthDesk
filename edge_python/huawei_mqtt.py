"""
智能健康桌面管家 - 华为云 IoTDA MQTT 上传模块 v1

功能：
1. 连接华为云 IoTDA MQTT/MQTTS。
2. 将当前 CloudPayload 转换成华为云属性上报格式。
3. 发布到属性上报 Topic：
   $oc/devices/{device_id}/sys/properties/report

依赖：
    pip install paho-mqtt

说明：
- 本模块不负责生成华为云 ClientId/Username/Password。
- 推荐先用华为云官方 MQTT ClientId Generator，根据 DeviceId 和 DeviceSecret 生成连接参数。
- 然后把生成的参数填入 config.py。
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict, Optional

import config


try:
    import paho.mqtt.client as mqtt
except ImportError as exc:
    raise ImportError("缺少 paho-mqtt，请运行：pip install paho-mqtt") from exc


class HuaweiIoTMQTTClient:
    def __init__(self) -> None:
        self.host = str(getattr(config, "HUAWEI_MQTT_HOST", "")).strip()
        self.port = int(getattr(config, "HUAWEI_MQTT_PORT", 8883))
        self.device_id = str(getattr(config, "HUAWEI_DEVICE_ID", "")).strip()

        self.client_id = str(getattr(config, "HUAWEI_CLIENT_ID", "")).strip()
        self.username = str(getattr(config, "HUAWEI_USERNAME", "")).strip()
        self.password = str(getattr(config, "HUAWEI_PASSWORD", "")).strip()

        self.service_id = str(getattr(config, "HUAWEI_SERVICE_ID", "HealthDesk")).strip()

        self.use_tls = bool(getattr(config, "HUAWEI_USE_TLS", True))
        self.enable_upload = bool(getattr(config, "ENABLE_HUAWEI_UPLOAD", False))

        self.connected = False
        self.client: Optional[mqtt.Client] = None

        self.report_topic = f"$oc/devices/{self.device_id}/sys/properties/report"

    def connect(self) -> bool:
        """
        连接华为云 IoTDA。
        """
        if not self.enable_upload:
            print("[HuaweiMQTT] ENABLE_HUAWEI_UPLOAD=False，跳过连接")
            return False

        self._check_config()

        # 如果之前有残留连接，先断开
        if self.client is not None:
            try:
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:
                pass
            self.client = None
            self.connected = False

        # paho-mqtt 2.x 推荐使用 CallbackAPIVersion.VERSION2；
        # 为兼容旧版本，这里做 try。
        try:
            self.client = mqtt.Client(
                client_id=self.client_id,
                protocol=mqtt.MQTTv311,
            )
        except TypeError:
            self.client = mqtt.Client(client_id=self.client_id)

        self.client.username_pw_set(self.username, self.password)

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_publish = self._on_publish

        if self.use_tls:
            self.client.tls_set()
            self.client.tls_insecure_set(True)

        print(f"[HuaweiMQTT] 正在连接：{self.host}:{self.port}")
        self.client.connect(self.host, self.port, keepalive=60)
        self.client.loop_start()

        # 等待连接结果
        start = time.time()
        while not self.connected and time.time() - start < 8:
            time.sleep(0.1)

        if self.connected:
            print("[HuaweiMQTT] 连接成功")
        else:
            print("[HuaweiMQTT] 连接超时或失败")

        return self.connected

    def publish_payload(self, cloud_payload: Dict[str, Any]) -> bool:
        """
        将项目内部 CloudPayload 上传到华为云 IoTDA。

        输入是我们主程序里的 payload，例如：
            {
                "temperature": 27.2,
                "humidity": 60.0,
                "posture_status": "head_down",
                ...
            }

        实际上传给华为云的格式是：
            {
              "services": [
                {
                  "service_id": "HealthDesk",
                  "properties": {...}
                }
              ]
            }
        """
        if not self.enable_upload:
            return False

        if self.client is None or not self.connected:
            print("[HuaweiMQTT] 未连接，尝试重连")
            if not self.connect():
                return False

        msg = self.build_property_report(cloud_payload)
        payload_text = json.dumps(msg, ensure_ascii=False)

        result = self.client.publish(self.report_topic, payload_text, qos=1)

        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            print(f"[HuaweiMQTT] 发布失败 rc={result.rc}")
            return False

        print(f"[HuaweiMQTT] 已发布属性上报：{payload_text}")
        return True

    def build_property_report(self, cloud_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        构造华为云属性上报格式。

        注意：
        properties 中的字段名必须和你在华为云产品模型中创建的属性名一致。
        """
        properties = self._filter_properties(cloud_payload)

        return {
            "services": [
                {
                    "service_id": self.service_id,
                    "properties": properties,
                }
            ]
        }

    def disconnect(self) -> None:
        if self.client is not None:
            self.client.loop_stop()
            self.client.disconnect()
            self.client = None
        self.connected = False
        print("[HuaweiMQTT] 已断开连接")

    def _filter_properties(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        只上传适合放进产品模型的字段。

        如果你在华为云产品模型里只建了一部分字段，也可以删掉这里对应字段。
        """
        allowed_keys = [
            # 环境
            "temperature",
            "humidity",
            "light_value",
            "light_status",

            # 在座
            "pir",
            "person_detected",
            "is_sitting",

            # 姿态
            "pose_detected",
            "posture_status",
            "head_down",
            "head_down_seconds",

            # 眼部
            "face_detected",
            "eyes_closed",
            "closed_eye_seconds",
            "eye_status",
            "blink_count",

            # 时间统计
            "sitting_seconds",
            "sitting_minutes",

            # 设备状态
            "fan_state",
            "led_state",
            "buzzer_state",

            # 健康状态
            "alert_count",
            "risk_level",
            "health_status",
            "health_advice",
            "advice_source",
            "voice_queued",
        ]

        result: Dict[str, Any] = {}
        for key in allowed_keys:
            if key in payload:
                value = payload[key]

                # 华为云属性模型不一定喜欢 null，这里跳过 None
                if value is None:
                    continue

                # 尽量避免上传超长文本
                if isinstance(value, str) and len(value) > 256:
                    value = value[:256]

                result[key] = value

        return result

    def _check_config(self) -> None:
        missing = []

        if not self.host:
            missing.append("HUAWEI_MQTT_HOST")
        if not self.device_id:
            missing.append("HUAWEI_DEVICE_ID")
        if not self.client_id:
            missing.append("HUAWEI_CLIENT_ID")
        if not self.username:
            missing.append("HUAWEI_USERNAME")
        if not self.password:
            missing.append("HUAWEI_PASSWORD")

        if missing:
            raise ValueError(f"华为云 MQTT 配置缺失：{missing}")

    def _on_connect(self, client, userdata, flags, rc, *extra) -> None:
        if rc == 0:
            self.connected = True
            print("[HuaweiMQTT] on_connect success")
        else:
            self.connected = False
            print(f"[HuaweiMQTT] on_connect failed rc={rc}")

    def _on_disconnect(self, client, userdata, rc, *extra) -> None:
        self.connected = False
        print(f"[HuaweiMQTT] disconnected rc={rc}")

    def _on_publish(self, client, userdata, mid, *extra) -> None:
        print(f"[HuaweiMQTT] publish ack mid={mid}")


if __name__ == "__main__":
    # 单独测试构造格式，不真正连接
    demo_payload = {
        "temperature": 27.2,
        "humidity": 60.0,
        "pir": 1,
        "person_detected": True,
        "is_sitting": True,
        "posture_status": "head_down",
        "head_down": True,
        "head_down_seconds": 10,
        "eye_status": "normal",
        "sitting_minutes": 0,
        "fan_state": 1,
        "led_state": 1,
        "buzzer_state": 0,
        "risk_level": "attention",
        "health_status": "posture_warning",
        "health_advice": "建议抬高视线，放松肩颈。",
        "advice_source": "llm_api",
        "voice_queued": True,
    }

    client = HuaweiIoTMQTTClient()
    print(json.dumps(client.build_property_report(demo_payload), ensure_ascii=False, indent=2))
