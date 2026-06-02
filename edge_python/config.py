"""
智能健康桌面管家 - 配置文件 v3

本版本加入 LLM 健康建议模块。

核心规则：
1. 低头：连续 10 秒触发 posture_warning。
2. 久坐：连续 10 分钟触发 long_sitting。
3. 闭眼：连续 6 秒触发 eye_fatigue_warning。
4. 温度：>=28℃ 开风扇，<=26℃ 关风扇。
5. LLM：事件首次触发时生成一次建议，状态持续期间不重复生成。
"""

DEVICE_ID = "health_desk_001"

# =========================
# 串口配置
# =========================

SERIAL_PORT = "COM7"
BAUD_RATE = 9600
SERIAL_TIMEOUT = 1

# 当前是否使用模拟串口
# 硬件没接时用 True，接 Arduino 后改 False
USE_MOCK_SERIAL = False

# 当前是否使用模拟视觉
# True：不用摄像头，使用模拟视觉
# False：使用真实摄像头 YOLO + MediaPipe
USE_MOCK_VISION = False

# 真实视觉模式下，是否启用闭眼检测
ENABLE_EYE_DETECTION = True

# =========================
# 循环与上传配置
# =========================

LOOP_INTERVAL_SECONDS = 1
UPLOAD_INTERVAL_SECONDS = 5

# 模拟视觉时可以加速；真实摄像头时 main.py 会按 LOOP_INTERVAL_SECONDS 运行
MOCK_SLEEP_SECONDS = 0.05

# =========================
# 健康提醒阈值
# =========================

# 连续低头 10 秒后提醒
HEAD_DOWN_WARNING_SECONDS = 10

# 连续久坐 10 分钟后提醒
LONG_SITTING_THRESHOLD_MINUTES = 10

# 连续闭眼 6 秒后提醒
EYE_FATIGUE_WARNING_SECONDS = 6.0

# 用户离座多久后清零久坐时间，单位秒
ABSENT_RESET_SECONDS = 120

# =========================
# 温度控制阈值
# =========================

# 温度 >= 28℃：风扇开启
FAN_ON_TEMP = 28.0

# 温度 <= 26℃：风扇关闭
FAN_OFF_TEMP = 26.0

# =========================
# 暂时不用的拓展项
# =========================

ENABLE_LYING_DETECTION = False
ENABLE_STATIC_DETECTION = False

# =========================
# 大模型建议配置
# =========================

# 是否启用 LLM 建议模块
ENABLE_LLM_ADVICE = True

# 是否调用真实大模型 API
ENABLE_LLM_API = True

# 模拟大模型输出，适合无 API key 阶段
USE_MOCK_LLM = False

# LLM 提供商选择
LLM_PROVIDER = "deepseek"
LLM_BASE_URL = "https://api.deepseek.com"
LLM_MODEL_NAME = "deepseek-v4-flash"

# API Key：留空则从环境变量 DEEPSEEK_API_KEY 读取
LLM_API_KEY = ""

# 同一类事件恢复后才能再次生成建议
LLM_MIN_INTERVAL_SECONDS = 30

# LLM 输出长度限制
LLM_MAX_ADVICE_CHARS = 80

# =========================
# 语音播报配置
# =========================

# 是否启用电脑语音播报
ENABLE_VOICE_SPEAK = True

# 语音后端：powershell（Windows 默认，稳定）或 pyttsx3
VOICE_BACKEND = "powershell"

# 语速（仅 powershell 有效）：-2 慢，0 正常，2 快
VOICE_RATE = 0

# 音量，范围 0.0 ~ 1.0
VOICE_VOLUME = 1.0

# 是否避免连续重复播报同一句话
VOICE_DEDUPLICATE = True

# 哪些健康状态需要播报
# 默认不播报 temperature_high，避免温度模拟偏高时太吵。
VOICE_SPEAK_STATUSES = {
    "posture_warning",
    "eye_fatigue_warning",
    "long_sitting",
    "high_risk",
}

# =========================
# 华为云 IoTDA MQTT 配置
# =========================

# 是否启用华为云上传
ENABLE_HUAWEI_UPLOAD = True

# 从华为云 IoTDA 控制台「总览 -> 接入信息」获取
HUAWEI_MQTT_HOST = "xxxxxxxx.iotda-device.cn-north-4.myhuaweicloud.com"
HUAWEI_MQTT_PORT = 8883
HUAWEI_USE_TLS = True

# 你的设备 ID，格式如：{product_node_id}_health_desk_001
HUAWEI_DEVICE_ID = "xxxxxxxx_health_desk_001"

# 产品模型中的服务 ID
HUAWEI_SERVICE_ID = "HealthDesk"

# 用华为云 MQTT ClientId Generator 生成
HUAWEI_CLIENT_ID = "xxxxxxxx_0_0_2026060100"
HUAWEI_USERNAME = "xxxxxxxx_health_desk_001"
HUAWEI_PASSWORD = "xxxxxxxx"

# =========================
# 小程序远程控制配置
# =========================

ENABLE_REMOTE_CONTROL = True
CONTROL_API_URL = "http://127.0.0.1:8000/api/healthdesk/control"
CONTROL_POLL_INTERVAL = 1.0
