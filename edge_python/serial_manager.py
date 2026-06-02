"""
智能健康桌面管家 - 串口数据解析与控制指令构造
"""

from __future__ import annotations
from typing import Dict, Any

REQUIRED_FIELDS = {"TEMP", "HUM", "PIR", "FAN", "LED", "BUZ"}


def parse_serial_line(line: str) -> Dict[str, Any]:
    """
    解析 Arduino 串口数据。

    支持格式：

    旧版：
        TEMP:26.7,HUM:58,PIR:1,FAN:0,LED:0,BUZ:0

    新版：
        TEMP:26.7,HUM:58,LIGHT:50,LIGHT_STATUS:normal,PIR:0,FAN:0,LED:0,BUZ:0

    返回：
        {
            "temperature": 26.7,
            "humidity": 58.0,
            "light_value": 50,
            "light_status": "normal",
            "pir": 0,
            "fan_state": 0,
            "led_state": 0,
            "buzzer_state": 0,
        }
    """
    if not line or not line.strip():
        raise ValueError("empty serial line")

    raw = line.strip()
    parts = raw.split(",")
    raw_data: Dict[str, str] = {}

    for part in parts:
        if ":" not in part:
            raise ValueError(f"invalid field format: {part}")

        key, value = part.split(":", 1)
        raw_data[key.strip().upper()] = value.strip()

    missing = REQUIRED_FIELDS - set(raw_data.keys())
    if missing:
        raise ValueError(f"missing required fields: {sorted(missing)}")

    try:
        temperature = float(raw_data["TEMP"])
        humidity = float(raw_data["HUM"])

        # LIGHT 是新版字段，兼容旧 Arduino
        light_value = int(float(raw_data.get("LIGHT", 0)))
        light_status = str(raw_data.get("LIGHT_STATUS", "unknown"))

        pir = int(raw_data["PIR"])
        fan_state = int(raw_data.get("FAN", 0))
        led_state = int(raw_data.get("LED", 0))
        buzzer_state = int(raw_data.get("BUZ", 0))

        parsed = {
            "temperature": temperature,
            "humidity": humidity,
            "light_value": light_value,
            "light_status": light_status,
            "pir": pir,
            "fan_state": fan_state,
            "led_state": led_state,
            "buzzer_state": buzzer_state,
        }
    except ValueError as exc:
        raise ValueError(f"failed to convert serial values: {raw}") from exc

    for key in ["pir", "fan_state", "led_state", "buzzer_state"]:
        if parsed[key] not in (0, 1):
            raise ValueError(f"{key} must be 0 or 1, got {parsed[key]}")

    return parsed


def build_control_command(fan: int | None = None, led: int | None = None, buzzer: int | None = None) -> str:
    fields = []
    if fan is not None:
        fields.append(f"FAN:{int(bool(fan))}")
    if led is not None:
        fields.append(f"LED:{int(bool(led))}")
    if buzzer is not None:
        fields.append(f"BUZ:{int(bool(buzzer))}")
    return ",".join(fields)
