from __future__ import annotations

import json
import time
import urllib.request
from typing import Any, Dict


DEFAULT_CONTROL = {
    "control_mode": "auto",
    "manual_led_state": 0,
    "manual_fan_level": 0,
}


class ControlClient:
    def __init__(self, url: str, poll_interval: float = 1.0) -> None:
        self.url = url
        self.poll_interval = poll_interval
        self.last_fetch_time = 0.0
        self.cached_control = dict(DEFAULT_CONTROL)

    def get_control(self) -> Dict[str, Any]:
        now = time.time()

        if now - self.last_fetch_time < self.poll_interval:
            return self.cached_control

        self.last_fetch_time = now

        try:
            with urllib.request.urlopen(self.url, timeout=0.8) as resp:
                text = resp.read().decode("utf-8")
            body = json.loads(text)

            if body.get("success") and isinstance(body.get("control"), dict):
                control = dict(DEFAULT_CONTROL)
                control.update(body["control"])

                control["control_mode"] = (
                    "manual" if control.get("control_mode") == "manual" else "auto"
                )
                control["manual_led_state"] = 1 if int(control.get("manual_led_state", 0)) else 0
                control["manual_fan_level"] = max(
                    0,
                    min(3, int(control.get("manual_fan_level", 0))),
                )

                self.cached_control = control

        except Exception as exc:
            print(f"[ControlClient] 获取控制状态失败，使用缓存：{exc}")

        return self.cached_control
