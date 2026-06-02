"""
智能健康桌面管家 - 模拟串口模块
"""

from __future__ import annotations
from dataclasses import dataclass


@dataclass
class MockSerialFrame:
    temperature: float
    humidity: float
    pir: int
    fan_state: int = 0
    led_state: int = 0
    buzzer_state: int = 0

    def to_serial_line(self) -> str:
        return (
            f"TEMP:{self.temperature:.1f},"
            f"HUM:{self.humidity:.0f},"
            f"PIR:{self.pir},"
            f"FAN:{self.fan_state},"
            f"LED:{self.led_state},"
            f"BUZ:{self.buzzer_state}"
        )


class MockSerialReader:
    def __init__(self) -> None:
        self.index = 0
        self.fan_state = 0
        self.led_state = 0
        self.buzzer_state = 0

    def update_device_state(self, fan=None, led=None, buzzer=None) -> None:
        if fan is not None:
            self.fan_state = int(bool(fan))
        if led is not None:
            self.led_state = int(bool(led))
        if buzzer is not None:
            self.buzzer_state = int(bool(buzzer))

    def read_line(self) -> str:
        return self._next_frame().to_serial_line()

    def _next_frame(self) -> MockSerialFrame:
        self.index += 1

        if self.index <= 20:
            temp, hum, pir = 26.5 + (self.index % 3) * 0.2, 58, 1
        elif self.index <= 40:
            temp, hum, pir = 28.5 + (self.index % 4) * 0.2, 62, 1
        elif self.index <= 80:
            temp, hum, pir = 27.2, 60, 0 if self.index % 5 == 0 else 1
        elif self.index <= 100:
            temp, hum, pir = 26.0, 55, 0
        else:
            self.index = 0
            temp, hum, pir = 26.5, 58, 1

        return MockSerialFrame(temp, hum, pir, self.fan_state, self.led_state, self.buzzer_state)


def mock_vision_status(tick: int) -> dict:
    """
    模拟视觉状态。
    加入 eye_status，用于在没有摄像头时测试闭眼逻辑。
    """
    person_detected = tick <= 80
    head_down = 45 <= tick <= 70

    # 60-64 秒模拟短时间疲劳闭眼
    fatigue_eye = 60 <= tick <= 64

    if not person_detected:
        posture_status = "absent"
        face_detected = False
        eye_status = "unknown"
        eyes_closed = False
        closed_eye_seconds = 0.0
    elif head_down:
        posture_status = "head_down"
        face_detected = True
        eye_status = "fatigue_warning" if fatigue_eye else "normal"
        eyes_closed = fatigue_eye
        closed_eye_seconds = 2.0 if fatigue_eye else 0.0
    else:
        posture_status = "normal"
        face_detected = True
        eye_status = "normal"
        eyes_closed = False
        closed_eye_seconds = 0.0

    return {
        "person_detected": person_detected,
        "pose_detected": person_detected,
        "head_down": head_down,
        "hunch_back": False,
        "lying_on_desk": False,
        "long_static": False,
        "posture_status": posture_status,
        "confidence": 0.88 if person_detected else 0.0,

        "face_detected": face_detected,
        "eyes_closed": eyes_closed,
        "closed_eye_seconds": closed_eye_seconds,
        "blink_count": tick // 20 if person_detected else 0,
        "eye_status": eye_status,
        "ear": 0.16 if fatigue_eye else 0.28 if person_detected else None,
    }
