from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


CONTROL_FILE = Path(__file__).resolve().parent / "control_state.json"


DEFAULT_CONTROL_STATE: Dict[str, Any] = {
    "control_mode": "auto",
    "manual_led_state": 0,
    "manual_fan_level": 0,
}


def load_control_state() -> Dict[str, Any]:
    if not CONTROL_FILE.exists():
        save_control_state(DEFAULT_CONTROL_STATE)
        return dict(DEFAULT_CONTROL_STATE)

    try:
        with CONTROL_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}

    state = dict(DEFAULT_CONTROL_STATE)
    state.update(data)

    state["control_mode"] = str(state.get("control_mode", "auto"))
    if state["control_mode"] not in {"auto", "manual"}:
        state["control_mode"] = "auto"

    state["manual_led_state"] = 1 if int(state.get("manual_led_state", 0)) else 0

    fan_level = int(state.get("manual_fan_level", 0))
    if fan_level < 0:
        fan_level = 0
    if fan_level > 3:
        fan_level = 3
    state["manual_fan_level"] = fan_level

    return state


def save_control_state(state: Dict[str, Any]) -> Dict[str, Any]:
    old = load_control_state() if CONTROL_FILE.exists() else dict(DEFAULT_CONTROL_STATE)

    new_state = dict(old)
    new_state.update(state)

    if new_state.get("control_mode") not in {"auto", "manual"}:
        new_state["control_mode"] = "auto"

    new_state["manual_led_state"] = 1 if int(new_state.get("manual_led_state", 0)) else 0

    fan_level = int(new_state.get("manual_fan_level", 0))
    new_state["manual_fan_level"] = max(0, min(3, fan_level))

    with CONTROL_FILE.open("w", encoding="utf-8") as f:
        json.dump(new_state, f, ensure_ascii=False, indent=2)

    return new_state
