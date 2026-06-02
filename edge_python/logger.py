"""
智能健康桌面管家 - 简单日志模块
"""

from datetime import datetime


def log(module: str, message: str) -> None:
    now = datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] [{module}] {message}")
