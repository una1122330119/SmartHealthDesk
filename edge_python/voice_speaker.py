"""
智能健康桌面管家 - AI 语音播报模块 v2

v2 修复目标：
1. 解决 pyttsx3 在 Windows 上偶发“打印了 [Voice] 播报，但没有声音”的问题。
2. 默认优先使用 Windows PowerShell System.Speech 播报，每次播报独立调用，稳定性更好。
3. 保留 pyttsx3 作为备用后端。
4. 仍然使用队列，保证语音不重叠。

依赖：
    默认 Windows PowerShell 后端不需要额外 pip 包。
    如果使用 pyttsx3 后端，需要：
        pip install pyttsx3
"""

from __future__ import annotations

import queue
import subprocess
import threading
from typing import Optional


class VoiceSpeaker:
    def __init__(
        self,
        rate: int = 0,
        volume: float = 1.0,
        deduplicate: bool = True,
        backend: str = "powershell",
    ) -> None:
        """
        参数：
            rate:
                语速。
                powershell 后端建议 -2 ~ 2。
                pyttsx3 后端建议 160 ~ 190。
            volume:
                音量，0.0 ~ 1.0。
            deduplicate:
                是否避免连续重复播报同一句。
            backend:
                "powershell" 或 "pyttsx3"。
                Windows 推荐 powershell。
        """
        self.rate = rate
        self.volume = volume
        self.deduplicate = deduplicate
        self.backend = backend

        self._queue: queue.Queue[str] = queue.Queue()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._last_text: Optional[str] = None

    def start(self) -> None:
        """
        启动语音播报线程。
        """
        if self._worker is not None and self._worker.is_alive():
            return

        self._stop_event.clear()
        self._worker = threading.Thread(target=self._run, daemon=False)
        self._worker.start()

    def speak(self, text: str) -> None:
        """
        添加一条待播报文本。

        这里只入队，不直接播报。
        后台线程会一条一条播，避免声音重叠。
        """
        text = str(text).strip()
        if not text:
            return

        if self.deduplicate and text == self._last_text:
            return

        self._queue.put(text)
        self._last_text = text

    def stop(self) -> None:
        """
        停止语音线程。
        """
        self._stop_event.set()

        if self._worker is not None:
            self._worker.join(timeout=3)

    def _run(self) -> None:
        """
        后台线程：不断从队列中取文本并播报。
        """
        while not self._stop_event.is_set():
            try:
                text = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            try:
                print(f"[Voice] 播报：{text}")

                if self.backend == "pyttsx3":
                    self._speak_with_pyttsx3(text)
                else:
                    self._speak_with_powershell(text)

                print("[Voice] 播报完成")

            except Exception as exc:
                print(f"[VoiceError] 播报失败：{exc}")
            finally:
                self._queue.task_done()

    def _speak_with_powershell(self, text: str) -> None:
        """
        Windows PowerShell System.Speech 播报。

        优点：
        - 每条语音独立调用，避免 pyttsx3 连续播报失声。
        - 不需要 pip 安装额外包。
        """
        # 防止单引号破坏 PowerShell 字符串
        safe_text = text.replace("'", "''")

        # System.Speech 的 Rate 范围一般是 -10 ~ 10
        rate = self.rate
        if rate > 10:
            # 如果用户沿用 pyttsx3 的 180 语速，这里映射成 0
            rate = 0
        if rate < -10:
            rate = -10

        volume = int(max(0.0, min(float(self.volume), 1.0)) * 100)

        ps_script = (
            "Add-Type -AssemblyName System.Speech; "
            "$speak = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$speak.Rate = {int(rate)}; "
            f"$speak.Volume = {volume}; "
            f"$speak.Speak('{safe_text}'); "
            "$speak.Dispose();"
        )

        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def _speak_with_pyttsx3(self, text: str) -> None:
        """
        pyttsx3 播报备用方案。

        注意：
        Windows 上 pyttsx3 有时连续播报会不稳定，
        所以这里每条文本都重新初始化 engine。
        """
        try:
            import pythoncom
            pythoncom.CoInitialize()
        except Exception:
            pass

        try:
            import pyttsx3
        except ImportError as exc:
            raise ImportError("缺少 pyttsx3，请运行：pip install pyttsx3") from exc

        engine = pyttsx3.init()
        engine.setProperty("rate", int(self.rate) if self.rate > 10 else 180)
        engine.setProperty("volume", float(self.volume))
        engine.say(text)
        engine.runAndWait()
        engine.stop()

        try:
            import pythoncom
            pythoncom.CoUninitialize()
        except Exception:
            pass


if __name__ == "__main__":
    import time

    speaker = VoiceSpeaker(rate=0, volume=1.0, backend="powershell")
    speaker.start()

    speaker.speak("第一条测试语音，检测到你可能疲劳闭眼，建议休息一下。")
    speaker.speak("第二条测试语音，检测到你连续低头，建议抬高视线，放松肩颈。")
    speaker.speak("第三条测试语音，语音队列会一条一条播报，不会重叠。")

    time.sleep(15)
    speaker.stop()
