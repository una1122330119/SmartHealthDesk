"""
智能健康桌面管家 - Python 主程序 v5

当前版本：
1. 支持模拟串口。
2. 支持模拟视觉。
3. 支持真实 YOLOv8n-pose 姿态检测。
4. 支持 MediaPipe Face Mesh 闭眼 / 疲劳检测。
5. 支持 LLM 健康建议模块：
   - 同类事件 flag
   - 状态持续期间不重复生成
   - 状态恢复后重置
6. 支持电脑语音播报：
   - 使用队列，避免语音重叠
   - 只播报新生成的 LLM 建议
   - 默认不播报 temperature_high，避免太吵
"""

from __future__ import annotations

import json
import time

import config
from health_logic import HealthLogic
from logger import log
from mock_serial import MockSerialReader, mock_vision_status
from arduino_serial import ArduinoSerialReader
from control_client import ControlClient
from serial_manager import parse_serial_line, build_control_command

from llm.advice_cache import AdviceCache
from llm.llm_advisor import LLMAdvisor

try:
    from huawei_mqtt import HuaweiIoTMQTTClient
except ImportError:
    HuaweiIoTMQTTClient = None

try:
    from voice_speaker import VoiceSpeaker
except ImportError:
    VoiceSpeaker = None


DEFAULT_SPEAK_STATUSES = {
    "posture_warning",
    "eye_fatigue_warning",
    "long_sitting",
    "high_risk",
}


def build_serial_reader():
    if getattr(config, "USE_MOCK_SERIAL", True):
        return MockSerialReader()

    return ArduinoSerialReader(
        port=config.SERIAL_PORT,
        baud_rate=config.BAUD_RATE,
        timeout=config.SERIAL_TIMEOUT,
    )


def build_vision_reader():
    if config.USE_MOCK_VISION:
        return None

    from vision.pose_detector import PoseDetector

    detector = PoseDetector(enable_eye_detection=config.ENABLE_EYE_DETECTION)
    detector.start()
    return detector


def build_voice_speaker():
    """
    根据 config 配置创建语音播报器。

    默认：
    - ENABLE_VOICE_SPEAK = False 时不启用
    - 需要安装 pyttsx3
    """
    if not getattr(config, "ENABLE_VOICE_SPEAK", False):
        return None

    if VoiceSpeaker is None:
        log("Voice", "未找到 voice_speaker.py，语音播报未启用")
        return None

    speaker = VoiceSpeaker(
        rate=int(getattr(config, "VOICE_RATE", 180)),
        volume=float(getattr(config, "VOICE_VOLUME", 1.0)),
        deduplicate=bool(getattr(config, "VOICE_DEDUPLICATE", True)),
    )
    speaker.start()
    log("Voice", "语音播报模块已启动")
    return speaker


def should_speak_payload(payload: dict) -> bool:
    """
    判断当前健康状态是否需要语音播报。

    默认不播报 temperature_high，因为温度变化交给风扇处理即可，
    否则模拟温度偏高时可能会比较吵。
    """
    status = str(payload.get("health_status", "normal"))

    speak_statuses = getattr(config, "VOICE_SPEAK_STATUSES", DEFAULT_SPEAK_STATUSES)
    return status in speak_statuses


def maybe_update_health_advice(
    payload: dict,
    advisor: LLMAdvisor,
    cache: AdviceCache,
    voice_speaker=None,
) -> dict:
    """
    根据健康事件决定是否生成新的 LLM 建议。

    逻辑：
    1. normal / absent 不生成新建议。
    2. 某类事件首次触发时生成一次。
    3. 状态持续期间复用缓存建议。
    4. 状态恢复后，对应 flag 重置。
    5. 只有“新生成建议”时才加入语音队列，cache 不播报。
    """
    if not getattr(config, "ENABLE_LLM_ADVICE", True):
        return payload

    if cache.should_generate(payload):
        advice = advisor.generate_advice(payload)
        cache.mark_generated(payload, advice)

        payload["health_advice"] = advice
        payload["advice_source"] = "llm_mock" if getattr(config, "USE_MOCK_LLM", True) else "llm_api"

        log("LLM", f"生成新建议：{advice}")

        if voice_speaker is not None and should_speak_payload(payload):
            voice_speaker.speak(advice)
            payload["voice_queued"] = True
        else:
            payload["voice_queued"] = False

        return payload

    cached = cache.get_cached_advice(payload)
    if cached:
        payload["health_advice"] = cached
        payload["advice_source"] = "cache"
    else:
        payload["advice_source"] = "fallback"

    payload["voice_queued"] = False
    return payload


def run_loop() -> None:
    serial_reader = build_serial_reader()
    health_logic = HealthLogic()
    pose_detector = build_vision_reader()

    advisor = LLMAdvisor()
    advice_cache = AdviceCache(
        min_interval_seconds=int(getattr(config, "LLM_MIN_INTERVAL_SECONDS", 30))
    )

    voice_speaker = build_voice_speaker()

    control_client = None
    if getattr(config, "ENABLE_REMOTE_CONTROL", False):
        control_client = ControlClient(
            url=config.CONTROL_API_URL,
            poll_interval=float(getattr(config, "CONTROL_POLL_INTERVAL", 1.0)),
        )

    huawei_client = None
    if getattr(config, "ENABLE_HUAWEI_UPLOAD", False):
        if HuaweiIoTMQTTClient is None:
            log("HuaweiMQTT", "未找到 huawei_mqtt.py，华为云上传未启用")
        else:
            huawei_client = HuaweiIoTMQTTClient()
            huawei_client.connect()

    log("System", "智能健康桌面管家 Python 主程序启动")
    log("System", f"USE_MOCK_SERIAL={config.USE_MOCK_SERIAL}")
    log("System", f"USE_MOCK_VISION={config.USE_MOCK_VISION}")
    log("System", f"ENABLE_EYE_DETECTION={config.ENABLE_EYE_DETECTION}")
    log("System", f"ENABLE_LLM_ADVICE={getattr(config, 'ENABLE_LLM_ADVICE', False)}")
    log("System", f"USE_MOCK_LLM={getattr(config, 'USE_MOCK_LLM', True)}")
    log("System", f"ENABLE_VOICE_SPEAK={getattr(config, 'ENABLE_VOICE_SPEAK', False)}")

    last_upload_tick = 0
    last_event_key = None

    try:
        tick = 0
        while True:
            tick += 1
            raw_line = serial_reader.read_line()
            log("SerialRaw", raw_line)

            try:
                sensor_data = parse_serial_line(raw_line)
            except ValueError as exc:
                log("SerialError", str(exc))
                continue

            if config.USE_MOCK_VISION:
                vision_data = mock_vision_status(tick)
            else:
                assert pose_detector is not None
                vision_data = pose_detector.read_status(dt_seconds=config.LOOP_INTERVAL_SECONDS)

            result = health_logic.update(
                sensor_data=sensor_data,
                vision_data=vision_data,
                dt_seconds=config.LOOP_INTERVAL_SECONDS,
            )

            control = result["control"]
            payload = result["payload"]

            # LLM 建议模块 + 语音播报模块
            payload = maybe_update_health_advice(
                payload=payload,
                advisor=advisor,
                cache=advice_cache,
                voice_speaker=voice_speaker,
            )

            # 远程控制状态
            remote_control = {
                "control_mode": "auto",
                "manual_led_state": 0,
                "manual_fan_level": 0,
            }

            if control_client is not None:
                remote_control = control_client.get_control()

            control_mode = remote_control.get("control_mode", "auto")
            manual_led_state = int(remote_control.get("manual_led_state", 0))
            manual_fan_level = int(remote_control.get("manual_fan_level", 0))

            temperature = float(payload.get("temperature", 0))

            if control_mode == "manual":
                fan_level = manual_fan_level
                light_auto = 0
                led_out = manual_led_state
            else:
                light_auto = 1
                led_out = 0

                # 自动风扇逻辑：两阈值回差
                if temperature >= config.FAN_ON_TEMP:
                    fan_level = 1
                elif temperature <= config.FAN_OFF_TEMP:
                    fan_level = 0
                else:
                    fan_level = int(control.get("fan", 0))

            command = build_control_command(
                fan=fan_level,
                led=led_out,
                buzzer=0,
            )

            serial_reader.update_device_state(
                fan=int(fan_level > 0),
                led=led_out,
                buzzer=0,
                fan_level=fan_level,
                light_auto=light_auto,
            )

            # 用实际控制值覆盖 payload，确保小程序显示正确
            payload["fan_state"] = int(fan_level > 0)
            payload["led_state"] = led_out
            payload["buzzer_state"] = 0

            log(
                "Vision",
                f"person={vision_data.get('person_detected')} "
                f"posture={vision_data.get('posture_status')} "
                f"eye={vision_data.get('eye_status')} "
                f"closed={vision_data.get('closed_eye_seconds', 0)}s"
            )
            log(
                "State",
                f"sitting={payload['is_sitting']} "
                f"sitting_min={payload['sitting_minutes']} "
                f"head_down_sec={payload.get('head_down_seconds', 0)} "
                f"risk={payload['risk_level']} "
                f"status={payload['health_status']} "
                f"advice_source={payload.get('advice_source')} "
                f"voice_queued={payload.get('voice_queued')}"
            )
            log("Control", command)

            event_key = (
                payload["is_sitting"],
                payload["posture_status"],
                payload["eye_status"],
                payload["risk_level"],
                payload["health_status"],
                payload["fan_state"],
                payload["led_state"],
                payload["buzzer_state"],
                payload.get("health_advice", ""),
                payload.get("voice_queued", False),
            )

            should_upload_by_time = (tick - last_upload_tick) >= config.UPLOAD_INTERVAL_SECONDS
            should_upload_by_event = event_key != last_event_key

            if should_upload_by_time or should_upload_by_event:
                last_upload_tick = tick
                last_event_key = event_key
                log("CloudPayload", json.dumps(payload, ensure_ascii=False))

                if huawei_client is not None:
                    huawei_client.publish_payload(payload)

                print("-" * 100)

            if config.USE_MOCK_VISION:
                time.sleep(config.MOCK_SLEEP_SECONDS)
            else:
                time.sleep(config.LOOP_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        log("System", "用户手动停止程序")
    finally:
        if pose_detector is not None:
            pose_detector.stop()

        if voice_speaker is not None:
            voice_speaker.stop()

        if huawei_client is not None:
            huawei_client.disconnect()

        if hasattr(serial_reader, "close"):
            serial_reader.close()

    log("System", "程序结束")


if __name__ == "__main__":
    run_loop()
