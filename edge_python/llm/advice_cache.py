"""
智能健康桌面管家 - 建议生成事件缓存

核心思想：
1. 每种健康事件有自己的 flag。
2. 事件首次触发时生成一次建议。
3. 事件持续期间不重复生成。
4. 状态恢复后重置对应 flag。
5. 额外保留短冷却，防止识别抖动造成重复生成。
"""

from __future__ import annotations

import time
from typing import Dict, Any, Optional


class AdviceCache:
    def __init__(self, min_interval_seconds: int = 30) -> None:
        self.min_interval_seconds = min_interval_seconds

        # 每种事件是否已经生成过建议
        self.event_flags: Dict[str, bool] = {
            "posture_warning": False,
            "eye_fatigue_warning": False,
            "long_sitting": False,
            "temperature_high": False,
            "high_risk": False,
        }

        # 每种事件上次生成时间
        self.last_generate_time: Dict[str, float] = {}

        # 每种事件上一次建议内容
        self.last_advice: Dict[str, str] = {}

        # 上一次的事件类型，用于检测状态切换
        self._last_event_type: str = ""

    def get_event_type(self, health_state: Dict[str, Any]) -> Optional[str]:
        """
        将 health_status 映射成建议事件类型。
        normal / absent 不触发 LLM 建议。
        """
        health_status = str(health_state.get("health_status", "normal"))

        if health_status in {
            "posture_warning",
            "eye_fatigue_warning",
            "long_sitting",
            "temperature_high",
            "high_risk",
        }:
            return health_status

        return None

    def should_generate(self, health_state: Dict[str, Any]) -> bool:
        """
        判断当前状态是否需要生成新建议。
        """
        event_type = self.get_event_type(health_state)
        if event_type is None:
            self.reset_recovered_events(health_state)
            self._last_event_type = ""
            return False

        # 先根据状态恢复情况重置 flag
        self.reset_recovered_events(health_state)

        # 健康事件类型发生了变化，强制为新事件生成建议
        if event_type != self._last_event_type:
            self._last_event_type = event_type
            # 清除旧事件的 flag，让新事件可以触发
            for key in list(self.event_flags.keys()):
                if key != event_type:
                    self.event_flags[key] = False
            self.event_flags[event_type] = False
            return True

        # 事件已经触发过且没有恢复，不重复生成
        if self.event_flags.get(event_type, False):
            return False

        # 防抖冷却：状态抖动时避免短时间内重复生成
        now = time.time()
        last_time = self.last_generate_time.get(event_type, 0.0)
        if now - last_time < self.min_interval_seconds:
            return False

        return True

    def mark_generated(self, health_state: Dict[str, Any], advice_text: str) -> None:
        """
        标记某个事件已经生成建议。
        """
        event_type = self.get_event_type(health_state)
        if event_type is None:
            return

        self.event_flags[event_type] = True
        self.last_generate_time[event_type] = time.time()
        self.last_advice[event_type] = advice_text

    def get_cached_advice(self, health_state: Dict[str, Any]) -> Optional[str]:
        """
        如果当前事件已经生成过建议，返回缓存建议。
        """
        event_type = self.get_event_type(health_state)
        if event_type is None:
            return None

        return self.last_advice.get(event_type)

    def reset_recovered_events(self, health_state: Dict[str, Any]) -> None:
        """
        状态恢复后重置对应 flag。

        规则：
        - 低头恢复：posture_warning flag = False
        - 睁眼恢复：eye_fatigue_warning flag = False
        - 离座 / 久坐清零：long_sitting flag = False
        - 温度 <= 26℃：temperature_high flag = False
        - high_risk 解除：high_risk flag = False
        """
        posture_status = str(health_state.get("posture_status", "unknown"))
        eye_status = str(health_state.get("eye_status", "unknown"))
        health_status = str(health_state.get("health_status", "normal"))
        is_sitting = bool(health_state.get("is_sitting", False))
        sitting_minutes = float(health_state.get("sitting_minutes", 0) or 0)
        temperature = float(health_state.get("temperature", 0) or 0)

        # 低头恢复后，允许下一次低头再次生成建议
        if posture_status != "head_down" and health_status != "posture_warning":
            self.event_flags["posture_warning"] = False

        # 眼睛恢复后，允许下一次疲劳闭眼再次生成建议
        if eye_status not in {"fatigue_warning", "eyes_closed"} and health_status != "eye_fatigue_warning":
            self.event_flags["eye_fatigue_warning"] = False

        # 离座后，久坐事件可以下次重新触发
        if not is_sitting or sitting_minutes <= 0:
            self.event_flags["long_sitting"] = False

        # 温度恢复到 26℃ 及以下后，温度提醒可以下次重新触发
        if temperature <= 26.0 and health_status != "temperature_high":
            self.event_flags["temperature_high"] = False

        # 只要当前不是 high_risk，就释放 high_risk
        if health_status != "high_risk":
            self.event_flags["high_risk"] = False
