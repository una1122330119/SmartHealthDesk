"""
智能健康桌面管家 - 大模型 Prompt 模板

本文件只负责把结构化健康状态转换成提示词。
"""

from __future__ import annotations

from typing import Dict, Any


STATUS_LABELS = {
    "normal": "状态正常",
    "absent": "用户离座",
    "temperature_high": "环境偏热",
    "posture_warning": "连续低头提醒",
    "eye_fatigue_warning": "疲劳闭眼提醒",
    "long_sitting": "久坐提醒",
    "high_risk": "高风险提醒",
}


POSTURE_LABELS = {
    "normal": "坐姿正常",
    "head_down": "低头",
    "absent": "离座",
    "unknown": "未知",
    "eye_occluded": "眼部遮挡",
}


EYE_LABELS = {
    "normal": "眼部状态正常",
    "eyes_closed": "短暂闭眼",
    "fatigue_warning": "疑似疲劳闭眼",
    "eye_occluded": "眼部遮挡",
    "unknown": "未知",
}


def build_health_advice_prompt(health_state: Dict[str, Any]) -> str:
    """
    根据当前健康状态构造大模型 prompt。
    """
    health_status = str(health_state.get("health_status", "unknown"))
    posture_status = str(health_state.get("posture_status", "unknown"))
    eye_status = str(health_state.get("eye_status", "unknown"))

    status_text = STATUS_LABELS.get(health_status, health_status)
    posture_text = POSTURE_LABELS.get(posture_status, posture_status)
    eye_text = EYE_LABELS.get(eye_status, eye_status)

    temperature = health_state.get("temperature", "未知")
    humidity = health_state.get("humidity", "未知")
    sitting_minutes = health_state.get("sitting_minutes", 0)
    head_down_seconds = health_state.get("head_down_seconds", 0)
    closed_eye_seconds = health_state.get("closed_eye_seconds", 0)
    alert_count = health_state.get("alert_count", 0)

    return f"""你是一个桌面健康管理助手。
请根据用户当前状态生成一句简短、温和、具体、可执行的健康建议。

要求：
1. 不要使用医学诊断语气。
2. 不要夸大风险。
3. 不要提到“我是AI”。
4. 不要超过 80 个汉字。
5. 建议要具体，比如“抬高视线”“起身活动”“远眺”“通风”等。

当前触发事件：{status_text}
当前姿态：{posture_text}
眼部状态：{eye_text}
连续在座：{sitting_minutes} 分钟
连续低头：{head_down_seconds} 秒
连续闭眼：{closed_eye_seconds} 秒
当前温度：{temperature} ℃
当前湿度：{humidity} %
今日提醒次数：{alert_count} 次

请只输出一句健康建议，不要输出解释。
"""
