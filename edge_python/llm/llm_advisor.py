"""
智能健康桌面管家 - DeepSeek 真实 API 版 LLM 健康建议模块

使用方式：
1. pip install openai
2. 设置环境变量 DEEPSEEK_API_KEY
3. config.py 中设置：
   ENABLE_LLM_API = True
   USE_MOCK_LLM = False
   LLM_PROVIDER = "deepseek"
   LLM_MODEL_NAME = "deepseek-v4-flash"

说明：
- DeepSeek API 兼容 OpenAI SDK，所以仍然使用 openai 这个 Python 包。
- 如果 API 调用失败，程序不会崩，会自动使用 fallback_advice。
"""

from __future__ import annotations

import os
from typing import Dict, Any

import config

try:
    from .prompt_templates import build_health_advice_prompt
except ImportError:
    from prompt_templates import build_health_advice_prompt


class LLMAdvisor:
    def __init__(self) -> None:
        self.enable_api = bool(getattr(config, "ENABLE_LLM_API", False))
        self.use_mock = bool(getattr(config, "USE_MOCK_LLM", True))

        # provider 当前支持 deepseek / openai 两种写法，默认 deepseek
        self.provider = str(getattr(config, "LLM_PROVIDER", "deepseek") or "deepseek").strip().lower()

        # DeepSeek API key 推荐放环境变量 DEEPSEEK_API_KEY
        # 如果 config.py 里设置了 LLM_API_KEY，也可以读取，但不推荐硬编码。
        self.api_key = str(getattr(config, "LLM_API_KEY", "") or "").strip()
        if not self.api_key:
            if self.provider == "deepseek":
                self.api_key = os.getenv("DEEPSEEK_API_KEY", "")
            else:
                self.api_key = os.getenv("OPENAI_API_KEY", "")

        # DeepSeek OpenAI-compatible base URL
        self.base_url = str(getattr(config, "LLM_BASE_URL", "") or "").strip()
        if not self.base_url:
            if self.provider == "deepseek":
                self.base_url = "https://api.deepseek.com"
            else:
                self.base_url = None

        # DeepSeek 推荐模型：deepseek-v4-flash
        model_name = str(getattr(config, "LLM_MODEL_NAME", "") or "").strip()
        if not model_name:
            model_name = "deepseek-v4-flash" if self.provider == "deepseek" else "gpt-4.1"
        if model_name == "health-advisor":
            model_name = "deepseek-v4-flash" if self.provider == "deepseek" else "gpt-4.1"
        self.model_name = model_name

        self.max_chars = int(getattr(config, "LLM_MAX_ADVICE_CHARS", 80))

    def generate_advice(self, health_state: Dict[str, Any]) -> str:
        """
        生成健康建议。

        优先级：
        1. USE_MOCK_LLM=True 或 ENABLE_LLM_API=False：模拟大模型输出
        2. 否则调用 DeepSeek/OpenAI-compatible API
        3. 如果 API 失败：规则兜底
        """
        if self.use_mock or not self.enable_api:
            return self._mock_generate(health_state)

        try:
            return self._call_chat_api(health_state)
        except Exception as exc:
            print(f"[LLM_ERROR] {self.provider} API 调用失败，使用兜底建议：{exc}")
            return self.fallback_advice(health_state)

    def _call_chat_api(self, health_state: Dict[str, Any]) -> str:
        """
        调用 OpenAI-compatible Chat Completions API。
        DeepSeek 支持 OpenAI-compatible API，所以这里可直接复用 OpenAI SDK。
        """
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ImportError("缺少 openai SDK，请运行：pip install openai") from exc

        if not self.api_key:
            raise RuntimeError(
                "API key 为空。DeepSeek 请设置环境变量 DEEPSEEK_API_KEY，或在 config.py 中设置 LLM_API_KEY。"
            )

        prompt = build_health_advice_prompt(health_state)

        if self.base_url:
            client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        else:
            client = OpenAI(api_key=self.api_key)

        response = client.chat.completions.create(
            model=self.model_name,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个温和、简短、具体的桌面健康管理助手。只输出一句健康建议。",
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=0.7,
            max_tokens=120,
        )

        text = response.choices[0].message.content
        text = str(text).strip()
        if not text:
            raise RuntimeError("empty LLM response")

        return self._limit(text)

    def _mock_generate(self, health_state: Dict[str, Any]) -> str:
        """
        模拟大模型输出。
        不联网，适合课堂演示前调试流程。
        """
        health_status = str(health_state.get("health_status", "normal"))

        if health_status == "posture_warning":
            seconds = int(health_state.get("head_down_seconds", 0) or 0)
            return self._limit(f"你已经连续低头约 {seconds} 秒啦，建议抬高视线，放松肩颈，顺便远眺半分钟。")

        if health_status == "eye_fatigue_warning":
            seconds = float(health_state.get("closed_eye_seconds", 0) or 0)
            return self._limit(f"检测到你闭眼约 {seconds:.0f} 秒，可能有点疲劳，建议暂停学习，闭目休息或远眺 1 分钟。")

        if health_status == "long_sitting":
            minutes = int(health_state.get("sitting_minutes", 0) or 0)
            return self._limit(f"你已经连续学习 {minutes} 分钟啦，建议起身活动 3 分钟，放松肩颈和眼睛。")

        if health_status == "temperature_high":
            temp = health_state.get("temperature", "")
            return self._limit(f"当前温度约 {temp}℃，系统已开启风扇，建议保持桌面环境通风。")

        if health_status == "high_risk":
            return self._limit("检测到久坐叠加姿态或疲劳风险，建议立即起身活动 3 分钟，喝口水并放松眼睛。")

        return self.fallback_advice(health_state)

    def fallback_advice(self, health_state: Dict[str, Any]) -> str:
        """
        API 失败或未启用时的兜底建议。
        """
        health_status = str(health_state.get("health_status", "normal"))
        eye_status = str(health_state.get("eye_status", "unknown"))
        temperature = float(health_state.get("temperature", 0) or 0)

        if health_status == "high_risk":
            return "检测到你连续学习较久，并且存在姿态或疲劳风险，建议立即起身活动 3 分钟。"

        if health_status == "eye_fatigue_warning" or eye_status == "fatigue_warning":
            return "检测到你可能出现疲劳闭眼状态，建议暂停学习，闭目休息或远眺 1 分钟。"

        if health_status == "long_sitting":
            return "你已经连续学习较久，建议起身活动 3 分钟，放松肩颈和眼睛。"

        if health_status == "posture_warning":
            return "检测到你已经连续低头一段时间，建议抬高视线，调整坐姿。"

        if health_status == "temperature_high" or temperature >= 28:
            return "当前温度偏高，风扇已开启，建议保持桌面环境通风。"

        return "当前状态良好，请继续保持健康坐姿。"

    def _limit(self, text: str) -> str:
        text = str(text).strip().replace("\n", " ")
        if len(text) > self.max_chars:
            return text[: self.max_chars].rstrip("，。,. ") + "。"
        return text
