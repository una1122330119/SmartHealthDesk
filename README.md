# SmartHealthDesk 智能健康桌面管家

AIoT 智能健康桌面管理系统，集成 **AI 姿态/疲劳检测 + DeepSeek 大模型建议 + 华为云 IoTDA + 微信小程序远程控制**。

## 功能概览

- **AI 视觉检测**：YOLOv8n-pose 人体姿态检测 + MediaPipe 闭眼疲劳检测
- **DeepSeek 大模型**：健康事件触发时自动生成个性化建议
- **语音播报**：Windows PowerShell TTS 语音提醒
- **Arduino 硬件**：DHT11 温湿度 + 光强传感器 + 风扇 PWM + LED
- **华为云 IoTDA**：MQTT 协议上传全部传感器与健康状态数据
- **微信小程序**：实时展示 + 远程手动控制灯/风扇
- **FastAPI 后端**：中转华为云设备影子数据

## 系统架构

```
摄像头 + 传感器 → Python 边缘计算 → DeepSeek → 语音播报
                              ↓
                        MQTT 上传华为云
                              ↓
                    FastAPI 后端查询设备影子
                              ↓
                       微信小程序展示 + 远程控制
```

## 项目结构

```
SmartHealthDesk/
├── edge_python/              # Python 边缘端（主程序）
│   ├── main.py               # 主循环
│   ├── config.py             # 配置文件（需修改）
│   ├── health_logic.py       # 健康判断逻辑
│   ├── huawei_mqtt.py        # 华为云 MQTT 上传
│   ├── serial_manager.py     # 串口解析
│   ├── arduino_serial.py     # Arduino 串口读写
│   ├── control_client.py     # 远程控制客户端
│   ├── voice_speaker.py      # 语音播报
│   ├── vision/               # 视觉检测模块
│   │   ├── pose_detector.py      # YOLOv8n-pose
│   │   ├── posture_analyzer.py   # 姿态分析
│   │   ├── eye_detector.py       # MediaPipe 闭眼检测
│   │   ├── posture_config.py     # 姿态阈值
│   │   └── eye_config.py         # 闭眼阈值
│   └── llm/                  # LLM 建议模块
│       ├── llm_advisor.py        # DeepSeek API
│       ├── advice_cache.py       # 建议缓存
│       └── prompt_templates.py   # 提示词模板
│
├── backend/                  # FastAPI 后端
│   ├── app.py                # API 接口
│   ├── config.py             # 从 .env 读取配置
│   ├── huawei_shadow.py      # 华为云设备影子查询
│   ├── control_state.py      # 远程控制状态管理
│   └── .env.example          # 环境变量模板
│
├── arduino/                  # Arduino 固件
│   └── SmartHealthDeskArduino/
│       └── SmartHealthDeskArduino.ino
│
└── miniprogram/              # 微信小程序
    ├── app.json
    └── pages/index/
        ├── index.js
        ├── index.wxml
        └── index.wxss
```

## 快速开始

### 1. 硬件准备

- Arduino Uno/Nano
- DHT11 温湿度传感器
- 光强传感器模块
- 5V 散热风扇（PWM 引脚）
- LED
- 摄像头（笔记本自带）

接线参考 `arduino/SmartHealthDeskArduino/SmartHealthDeskArduino.ino` 文件顶部引脚定义。

### 2. Python 依赖

```bash
cd edge_python
pip install -r requirements.txt
```

核心依赖：`pyserial`、`paho-mqtt`、`ultralytics`、`opencv-python`、`mediapipe`

### 3. 配置边缘端

编辑 `edge_python/config.py`：

| 配置项 | 说明 |
|--------|------|
| `SERIAL_PORT` | Arduino 串口号，默认 `"COM3"` |
| `USE_MOCK_SERIAL` | 无硬件时设为 `True` |
| `USE_MOCK_VISION` | 无摄像头时设为 `True` |
| `LLM_API_KEY` | DeepSeek API Key，留空从环境变量 `DEEPSEEK_API_KEY` 读取 |
| `USE_MOCK_LLM` | 暂无 API Key 时设为 `True` |
| `HUAWEI_MQTT_HOST` | 华为云 IoTDA MQTT 接入域名，需替换 |
| `HUAWEI_DEVICE_ID` | 设备 ID，需替换 |
| `HUAWEI_CLIENT_ID` | MQTT ClientId，用华为云工具生成，需替换 |
| `HUAWEI_USERNAME` | MQTT Username，等于 Device ID，需替换 |
| `HUAWEI_PASSWORD` | MQTT Password，用华为云工具生成，需替换 |

华为云 MQTT 连接参数请使用 **IoTDA 控制台 → 设备详情 → MQTT 连接参数生成** 生成。

### 4. 配置后端

```bash
cd backend
copy .env.example .env
pip install -r requirements.txt
```

编辑 `backend/.env`：

| 配置项 | 说明 |
|--------|------|
| `HUAWEICLOUD_SDK_AK` | 华为云访问密钥 AK |
| `HUAWEICLOUD_SDK_SK` | 华为云访问密钥 SK |
| `HUAWEICLOUD_PROJECT_ID` | 华为云项目 ID |
| `HUAWEI_IOTDA_ENDPOINT` | 应用侧 HTTPS 接入地址 |
| `HUAWEI_DEVICE_ID` | 设备 ID |

### 5. 华为云 IoTDA 配置

1. 创建产品：协议 MQTT，数据格式 JSON
2. 创建产品模型，服务 ID 设为 `HealthDesk`，添加属性（temperature、humidity、light_value、light_status、posture_status、eye_status、health_status、fan_state、led_state 等）
3. 注册设备
4. 使用 MQTT ClientId Generator 生成连接参数，填入 `config.py`

### 6. 启动

**终端 1 - 后端：**
```bash
cd backend
uvicorn app:app --host 0.0.0.0 --port 8000
```

**终端 2 - 边缘端：**
```bash
cd edge_python
python main.py
```

**终端 3 - 微信开发者工具：**
打开 `miniprogram/` 目录，勾选"不校验合法域名"，编译。

### 7. 小程序远程控制

- **自动模式**：光强控制灯、温度控制风扇
- **手动模式**：小程序开关灯、调节风扇 0-3 档

## 健康规则

| 事件 | 阈值 | 响应 |
|------|------|------|
| 连续低头 | 10 秒 | posture_warning + DeepSeek 建议 + 语音播报 |
| 连续闭眼 | 6 秒 | eye_fatigue_warning + DeepSeek 建议 + 语音播报 |
| 连续久坐 | 10 分钟 | long_sitting + 语音播报 |
| 温度偏高 | >=28℃ | 风扇自动开启（回差关 26℃） |
| 环境偏暗 | 光强阈值 | LED 自动开启 |

## 技术栈

- **视觉**：YOLOv8n-pose、MediaPipe Face Mesh、OpenCV
- **AI**：DeepSeek API
- **后端**：FastAPI + 华为云 IoTDA Python SDK
- **硬件**：Arduino + DHT11 + 光强传感器 + PWM 风扇
- **小程序**：微信原生框架（Glassmorphism UI）
- **协议**：MQTT/MQTTS + 串口 UART

## License

MIT
