"""
智能健康桌面管家 - Arduino 真实串口读取模块 v2

本版本适配硬件：
1. DHT11
2. 风扇
3. LED

不使用 PIR 和蜂鸣器。

但是为了兼容现有 Python 逻辑，Arduino 串口仍输出：
    TEMP:26.7,HUM:58.0,PIR:0,FAN:0,LED:0,BUZ:0

Python 下发：
    FAN:1,LED:0,BUZ:0

其中 BUZ 会发出，但 Arduino v2 会忽略蜂鸣器控制。
"""

from __future__ import annotations

import time
from typing import Optional

try:
    import serial
except ImportError as exc:
    raise ImportError("缺少 pyserial，请运行：pip install pyserial") from exc


class ArduinoSerialReader:
    def __init__(
        self,
        port: str,
        baud_rate: int = 9600,
        timeout: float = 1.0,
        startup_wait: float = 2.0,
    ) -> None:
        self.port = port
        self.baud_rate = baud_rate
        self.timeout = timeout

        self.ser: Optional[serial.Serial] = serial.Serial(
            port=self.port,
            baudrate=self.baud_rate,
            timeout=self.timeout,
        )

        # Arduino 打开串口后通常会自动复位，等它启动稳定
        time.sleep(startup_wait)

        print(f"[ArduinoSerial] 已连接 Arduino：{self.port}, baud={self.baud_rate}")

    def read_line(self) -> str:
        if self.ser is None:
            raise RuntimeError("Arduino 串口未打开")

        line = self.ser.readline().decode("utf-8", errors="ignore").strip()

        if not line:
            raise ValueError("Arduino 串口暂未读到数据")

        return line

    def update_device_state(
        self,
        fan: int = 0,
        led: int = 0,
        buzzer: int = 0,
        fan_level: int | None = None,
        light_auto: int = 1,
    ) -> None:
        """
        向 Arduino 下发控制命令。

        新版命令：
            FAN_LEVEL:2,LIGHT_AUTO:0,LED:1

        兼容旧版：
            如果没有传 fan_level，就用 fan 转成 0/1。
        """
        if self.ser is None:
            return

        if fan_level is None:
            fan_level = 1 if int(fan) else 0

        fan_level = max(0, min(3, int(fan_level)))
        light_auto = 1 if int(light_auto) else 0
        led = 1 if int(led) else 0

        cmd = f"FAN_LEVEL:{fan_level},LIGHT_AUTO:{light_auto},LED:{led}\n"
        self.ser.write(cmd.encode("utf-8"))
        self.ser.flush()

    def close(self) -> None:
        if self.ser is not None and self.ser.is_open:
            self.ser.close()
            print("[ArduinoSerial] 串口已关闭")

        self.ser = None
