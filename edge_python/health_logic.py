"""
智能健康桌面管家 - 健康判断逻辑 v2

本版本规则：
1. 离座 absent：立即生效。
2. 低头 head_down：连续 10 秒后触发 posture_warning。
3. 闭眼 fatigue_warning：连续闭眼 6 秒后触发 eye_fatigue_warning。
4. 久坐 long_sitting：连续在座 10 分钟后触发 long_sitting。
5. 温度 temperature_high：温度 >= 28℃ 开风扇，温度 <= 26℃ 关风扇。
6. 伏案 lying_on_desk 和长时间静止 long_static：本阶段暂不参与提醒。
7. 大模型暂不参与判断，只后续用于生成建议。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import time
from typing import Dict, Any

import config


@dataclass
class HealthState:
    is_sitting: bool = False

    # 时间累计
    sitting_seconds: int = 0
    absent_seconds: int = 0
    head_down_seconds: int = 0

    # 统计
    alert_count: int = 0

    # 执行器状态
    fan_state: int = 0
    led_state: int = 0
    buzzer_state: int = 0

    # 防止同一事件每秒重复增加提醒次数
    long_sitting_alerted: bool = False
    posture_alerted: bool = False
    eye_alerted: bool = False

    # 告警最小持续时间：防止快速恢复导致小程序错过
    last_warning_active_time: float = 0.0
    last_warning_status: str = "normal"
    last_warning_risk: str = "normal"


class HealthLogic:
    def __init__(self) -> None:
        self.state = HealthState()

    def update(self, sensor_data: Dict[str, Any], vision_data: Dict[str, Any], dt_seconds: int = 1) -> Dict[str, Any]:
        """
        输入：
            sensor_data：串口数据解析结果
            vision_data：视觉检测结果
            dt_seconds：本轮循环间隔

        输出：
            control：发给 Arduino 的控制状态
            payload：准备上传云端 / 小程序展示的数据
        """
        temperature = float(sensor_data.get("temperature", 0))
        humidity = float(sensor_data.get("humidity", 0))
        pir = int(sensor_data.get("pir", 0))

        # 新增：光强数据
        light_value = int(sensor_data.get("light_value", 0))
        light_status = str(sensor_data.get("light_status", "unknown"))

        # Arduino 返回的实际设备状态
        arduino_fan_state = int(sensor_data.get("fan_state", 0))
        arduino_led_state = int(sensor_data.get("led_state", 0))
        arduino_buzzer_state = int(sensor_data.get("buzzer_state", 0))

        person_detected = bool(vision_data.get("person_detected", False))
        posture_status = str(vision_data.get("posture_status", "unknown"))
        head_down = bool(vision_data.get("head_down", posture_status == "head_down"))

        eye_status = str(vision_data.get("eye_status", "unknown"))
        eyes_closed = bool(vision_data.get("eyes_closed", False))
        closed_eye_seconds = float(vision_data.get("closed_eye_seconds", 0.0) or 0.0)

        # 1. 判断是否在座
        is_sitting = self._judge_sitting(pir=pir, person_detected=person_detected)
        self._update_sitting_time(is_sitting=is_sitting, dt_seconds=dt_seconds)

        # 2. 低头累计：检测到低头不等于立刻提醒，连续达到阈值才提醒
        self._update_head_down_time(
            is_sitting=is_sitting,
            posture_status=posture_status,
            head_down=head_down,
            dt_seconds=dt_seconds,
        )

        # 3. 温度回差控制风扇
        self._update_fan_state(temperature=temperature)

        # 4. 综合健康状态判断
        risk_level, health_status = self._judge_health_status(
            is_sitting=is_sitting,
            temperature=temperature,
            posture_status=posture_status,
            eye_status=eye_status,
            closed_eye_seconds=closed_eye_seconds,
        )

        # 记录警告状态，用于告警保持
        if health_status not in {"normal", "absent"}:
            self.state.last_warning_status = health_status
        else:
            self.state.last_warning_status = "normal"

        # 5. 控制 LED / 蜂鸣器
        self._update_alert_devices(risk_level=risk_level, health_status=health_status)

        # 6. 生成兜底健康建议
        health_advice = self._fallback_advice(
            temperature=temperature,
            health_status=health_status,
            posture_status=posture_status,
            eye_status=eye_status,
        )

        payload = {
            "device_id": config.DEVICE_ID,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),

            # 环境
            "temperature": round(temperature, 1),
            "humidity": round(humidity, 1),

            # 光强
            "light_value": light_value,
            "light_status": light_status,

            # 在座
            "pir": pir,
            "person_detected": person_detected,
            "is_sitting": is_sitting,

            # 姿态
            "pose_detected": bool(vision_data.get("pose_detected", False)),
            "posture_status": posture_status,
            "head_down": head_down,
            "head_down_seconds": self.state.head_down_seconds,
            "head_down_minutes": self.state.head_down_seconds // 60,

            # 伏案 / 静止字段保留给小程序展示，但本阶段不参与提醒
            "hunch_back": bool(vision_data.get("hunch_back", False)),
            "lying_on_desk": bool(vision_data.get("lying_on_desk", False)),
            "long_static": bool(vision_data.get("long_static", False)),
            "static_minutes": 0,

            # 久坐
            "sitting_seconds": self.state.sitting_seconds,
            "sitting_minutes": self.state.sitting_seconds // 60,

            # 眼部
            "face_detected": bool(vision_data.get("face_detected", False)),
            "eyes_closed": eyes_closed,
            "closed_eye_seconds": round(closed_eye_seconds, 2),
            "blink_count": int(vision_data.get("blink_count", 0) or 0),
            "eye_status": eye_status,
            "ear": vision_data.get("ear", None),
            "eye_note": vision_data.get("eye_note", ""),

            # 设备
            "fan_state": self.state.fan_state,
            "led_state": arduino_led_state,
            "buzzer_state": 0,

            # 健康状态
            "alert_count": self.state.alert_count,
            "risk_level": risk_level,
            "health_status": health_status,
            "health_advice": health_advice,
        }

        return {
            "control": {
                "fan": self.state.fan_state,
                "led": 0,
                "buzzer": 0,
            },
            "payload": payload,
        }

    def _judge_sitting(self, pir: int, person_detected: bool) -> bool:
        """
        在座判断。

        当前版本以摄像头人体检测为主：
        - 摄像头检测到人：认为在座
        - 摄像头未检测到人：认为离座

        PIR 后续接硬件时作为辅助判断。
        """
        return bool(person_detected)

    def _update_sitting_time(self, is_sitting: bool, dt_seconds: int) -> None:
        if is_sitting:
            self.state.is_sitting = True
            self.state.sitting_seconds += dt_seconds
            self.state.absent_seconds = 0
        else:
            self.state.is_sitting = False
            self.state.absent_seconds += dt_seconds

            # 离座一段时间后清零久坐和提醒状态
            if self.state.absent_seconds >= config.ABSENT_RESET_SECONDS:
                self.state.sitting_seconds = 0
                self.state.head_down_seconds = 0
                self.state.long_sitting_alerted = False
                self.state.posture_alerted = False
                self.state.eye_alerted = False

    def _update_head_down_time(self, is_sitting: bool, posture_status: str, head_down: bool, dt_seconds: int) -> None:
        """
        低头累计逻辑。

        注意：
        - 检测到 head_down 只说明当前低头。
        - 只有连续低头达到 HEAD_DOWN_WARNING_SECONDS 才触发提醒。
        """
        if is_sitting and (posture_status == "head_down" or head_down):
            self.state.head_down_seconds += dt_seconds
        else:
            self.state.head_down_seconds = 0
            self.state.posture_alerted = False

    def _update_fan_state(self, temperature: float) -> None:
        """
        温度回差控制：
        - 温度 >= 28℃：风扇开启
        - 温度 <= 26℃：风扇关闭
        - 26℃ < 温度 < 28℃：保持原状态
        """
        if temperature >= config.FAN_ON_TEMP:
            self.state.fan_state = 1
        elif temperature <= config.FAN_OFF_TEMP:
            self.state.fan_state = 0

    def _judge_health_status(
        self,
        is_sitting: bool,
        temperature: float,
        posture_status: str,
        eye_status: str,
        closed_eye_seconds: float,
    ) -> tuple[str, str]:
        """
        健康状态优先级：

        1. 离座：absent
        2. 久坐 + 低头 / 疲劳闭眼：high_risk
        3. 疲劳闭眼：eye_fatigue_warning
        4. 久坐：long_sitting
        5. 连续低头超过阈值：posture_warning
        6. 温度过高：temperature_high
        7. 正常：normal
        """
        if not is_sitting:
            return "normal", "absent"

        sitting_minutes = self.state.sitting_seconds / 60.0

        long_sitting_triggered = sitting_minutes >= config.LONG_SITTING_THRESHOLD_MINUTES
        head_down_triggered = self.state.head_down_seconds >= config.HEAD_DOWN_WARNING_SECONDS

        # 低头造成眼部遮挡时，不作为疲劳闭眼
        eye_fatigue_valid = (
            eye_status == "fatigue_warning"
            and posture_status not in {"head_down", "lying_on_desk"}
            and closed_eye_seconds >= config.EYE_FATIGUE_WARNING_SECONDS
        )

        # 高风险：久坐叠加坐姿/眼部风险
        if long_sitting_triggered and (head_down_triggered or eye_fatigue_valid):
            self.state.last_warning_active_time = time.time()
            self.state.last_warning_risk = "danger"
            return "danger", "high_risk"

        # 疲劳闭眼：连续闭眼 6 秒
        if eye_fatigue_valid:
            self.state.last_warning_active_time = time.time()
            self.state.last_warning_risk = "warning"
            return "warning", "eye_fatigue_warning"

        # 久坐：连续在座 10 分钟
        if long_sitting_triggered:
            self.state.last_warning_active_time = time.time()
            self.state.last_warning_risk = "warning"
            return "warning", "long_sitting"

        # 低头：连续低头 10 秒
        if head_down_triggered:
            self.state.last_warning_active_time = time.time()
            self.state.last_warning_risk = "attention"
            return "attention", "posture_warning"

        # 温度：实时控制
        if temperature >= config.FAN_ON_TEMP:
            self.state.last_warning_active_time = time.time()
            self.state.last_warning_risk = "attention"
            return "attention", "temperature_high"

        # 告警最小持续时间：从最后一次真实警告算起，保持原风险等级和状态
        MIN_HOLD_SECONDS = 8.0
        since_last = time.time() - self.state.last_warning_active_time
        if since_last < MIN_HOLD_SECONDS and self.state.last_warning_status != "normal":
            return self.state.last_warning_risk, self.state.last_warning_status

        return "normal", "normal"

    def _update_alert_devices(self, risk_level: str, health_status: str) -> None:
        """
        设备提醒策略：
        - LED 和蜂鸣器暂不自动控制，留给小程序手动操作。
        - 只在这里统计提醒次数。
        """
        self.state.led_state = 0
        self.state.buzzer_state = 0

        if risk_level in {"danger", "warning", "attention"}:
            self._count_alert_once(health_status)

    def _count_alert_once(self, health_status: str) -> None:
        """
        同一种状态只记一次提醒次数，避免每秒重复增加。
        """
        if health_status == "long_sitting" and not self.state.long_sitting_alerted:
            self.state.alert_count += 1
            self.state.long_sitting_alerted = True

        if health_status == "posture_warning" and not self.state.posture_alerted:
            self.state.alert_count += 1
            self.state.posture_alerted = True

        if health_status == "eye_fatigue_warning" and not self.state.eye_alerted:
            self.state.alert_count += 1
            self.state.eye_alerted = True

        if health_status == "high_risk":
            if not self.state.long_sitting_alerted or not self.state.posture_alerted:
                self.state.alert_count += 1
            self.state.long_sitting_alerted = True
            self.state.posture_alerted = True

    def _fallback_advice(self, temperature: float, health_status: str, posture_status: str, eye_status: str) -> str:
        """
        规则兜底建议。
        后续接入大模型后，如果 API 调用失败，仍然可以使用这套建议。
        """
        if health_status == "high_risk":
            return "检测到你已经连续学习较久，并且存在低头或疲劳风险，建议立即起身活动 3 分钟，放松肩颈和眼睛。"

        if health_status == "eye_fatigue_warning":
            return "检测到你可能出现疲劳闭眼状态，建议暂停学习，闭目休息或远眺 1 分钟。"

        if health_status == "long_sitting":
            return "你已经连续学习较久，建议起身活动 3 分钟，放松肩颈和眼睛。"

        if health_status == "posture_warning":
            return "检测到你已经连续低头一段时间，建议抬高视线，调整坐姿。"

        if eye_status == "eye_occluded":
            return "检测到低头时眼部区域被遮挡，建议抬高视线并调整坐姿。"

        if temperature >= config.FAN_ON_TEMP:
            return "当前温度偏高，风扇已开启，建议保持桌面环境通风。"

        if health_status == "absent":
            return "当前用户离座，系统已暂停久坐计时。"

        return "当前状态良好，请继续保持健康坐姿。"
