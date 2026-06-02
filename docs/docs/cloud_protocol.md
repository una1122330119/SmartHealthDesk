# 华为云 MQTT 与小程序数据协议文档

> 文件名：`docs/cloud_protocol.md`  
> 版本：v1.0  
> 适用模块：Python 边缘计算端 ↔ 华为云 ↔ 微信小程序  
> 项目：智能健康桌面管家

---

## 1. 文档目的

本文档用于规范 Python 边缘计算端上传到华为云的数据格式，以及微信小程序从云端读取和展示的数据字段。

本项目中：

- Python 边缘计算端负责读取硬件数据、进行健康状态判断、执行姿态检测、生成大语言模型健康建议，并通过 MQTT 上传数据。
- 华为云负责接收、管理和转发设备数据。
- 微信小程序负责展示实时环境状态、用户健康状态、设备状态和健康建议。

为了保证 Python、华为云和微信小程序之间的数据一致，需要提前定义统一的数据字段、JSON 格式和状态枚举。

---

## 2. 云端通信整体流程

系统整体数据流如下：

```text
Arduino 硬件端
    ↓ 串口
Python 边缘计算端
    ↓ MQTT
华为云 IoT / 云端服务
    ↓ API / 数据订阅 / 云数据库
微信小程序展示端
```

Python 是数据上传方，微信小程序是数据展示方。

---

## 3. 通信模块职责

| 模块 | 职责 |
|---|---|
| Python 边缘计算端 | 生成健康状态数据，并通过 MQTT 上传 |
| 华为云 | 接收设备数据，提供云端数据管理能力 |
| 微信小程序 | 获取并展示实时状态、设备状态和健康建议 |

---

## 4. MQTT 基础配置

实际参数需要在华为云 IoTDA 创建设备后获得。

建议在 Python 中通过配置文件管理：

```python
HUAWEI_MQTT_HOST = "your_mqtt_host"
HUAWEI_MQTT_PORT = 1883
DEVICE_ID = "health_desk_001"
DEVICE_SECRET = "your_device_secret"
CLIENT_ID = "your_client_id"
USERNAME = "your_username"
PASSWORD = "your_password"
TOPIC_PROPERTY_REPORT = "your_property_report_topic"
```

注意：

1. 密钥、密码、Client ID 不要直接提交到公开仓库。
2. 可以放在 `.env` 或本地配置文件中。
3. 答辩展示时可以隐藏敏感字段。

---

## 5. 数据上传频率

建议分两类上传：

| 数据类型 | 上传频率 |
|---|---|
| 普通状态数据 | 3~5 秒一次 |
| 重要事件数据 | 状态变化时立即上传 |

### 5.1 普通状态数据

例如：

- 温度
- 湿度
- 是否在座
- 风扇状态
- LED 状态
- 蜂鸣器状态

建议每 3~5 秒上传一次。

### 5.2 重要事件数据

例如：

- 用户进入久坐状态
- 检测到低头
- 检测到疑似伏案
- 风扇状态变化
- 触发蜂鸣器提醒
- 大模型生成新的健康建议

建议立即上传，保证小程序及时刷新。

---

## 6. Python 上传 JSON 总格式

Python 上传至华为云的数据建议采用 JSON 格式：

```json
{
  "device_id": "health_desk_001",
  "timestamp": "2026-05-28 15:30:20",
  "environment": {
    "temperature": 29.2,
    "humidity": 62
  },
  "presence": {
    "pir": 1,
    "person_detected": true,
    "is_sitting": true
  },
  "posture": {
    "pose_detected": true,
    "posture_status": "head_down",
    "head_down": true,
    "hunch_back": false,
    "lying_on_desk": false,
    "long_static": false,
    "head_down_minutes": 12,
    "static_minutes": 8
  },
  "health": {
    "sitting_minutes": 48,
    "health_status": "posture_warning",
    "risk_level": "warning",
    "alert_count": 3,
    "health_advice": "你已经连续学习 48 分钟，并且有低头趋势。建议起身活动 3 分钟，放松肩颈。"
  },
  "device_state": {
    "fan_state": 1,
    "led_state": 1,
    "buzzer_state": 0
  }
}
```

这种分层结构清晰，适合后续扩展。

---

## 7. 简化版上传 JSON

如果华为云属性模型不方便使用嵌套 JSON，可以使用扁平格式：

```json
{
  "device_id": "health_desk_001",
  "timestamp": "2026-05-28 15:30:20",
  "temperature": 29.2,
  "humidity": 62,
  "pir": 1,
  "person_detected": true,
  "is_sitting": true,
  "pose_detected": true,
  "posture_status": "head_down",
  "head_down": true,
  "hunch_back": false,
  "lying_on_desk": false,
  "long_static": false,
  "sitting_minutes": 48,
  "head_down_minutes": 12,
  "static_minutes": 8,
  "fan_state": 1,
  "led_state": 1,
  "buzzer_state": 0,
  "alert_count": 3,
  "risk_level": "warning",
  "health_status": "posture_warning",
  "health_advice": "你已经连续学习 48 分钟，并且有低头趋势。建议起身活动 3 分钟，放松肩颈。"
}
```

### 7.1 本项目推荐

为了降低华为云和小程序开发难度，第一版建议使用**扁平 JSON 格式**。

理由：

1. 字段直接，便于小程序读取。
2. 便于华为云属性模型配置。
3. 便于调试和日志查看。
4. 不容易因为嵌套结构导致解析错误。

---

## 8. 字段说明

### 8.1 基础字段

| 字段 | 类型 | 示例 | 含义 |
|---|---|---|---|
| device_id | string | health_desk_001 | 设备编号 |
| timestamp | string | 2026-05-28 15:30:20 | 数据生成时间 |

---

### 8.2 环境字段

| 字段 | 类型 | 示例 | 含义 |
|---|---|---|---|
| temperature | float | 29.2 | 当前温度，单位 ℃ |
| humidity | float | 62 | 当前湿度，单位 % |

---

### 8.3 在座检测字段

| 字段 | 类型 | 示例 | 含义 |
|---|---|---|---|
| pir | int | 1 | PIR 状态，1 检测到人体活动，0 未检测到 |
| person_detected | bool | true | 摄像头是否检测到人 |
| is_sitting | bool | true | 系统综合判断用户是否在座 |

---

### 8.4 姿态检测字段

| 字段 | 类型 | 示例 | 含义 |
|---|---|---|---|
| pose_detected | bool | true | 是否检测到人体关键点 |
| posture_status | string | head_down | 当前姿态状态 |
| head_down | bool | true | 是否疑似低头 |
| hunch_back | bool | false | 是否疑似弯腰驼背 |
| lying_on_desk | bool | false | 是否疑似伏案 |
| long_static | bool | false | 是否长时间静止 |
| head_down_minutes | int | 12 | 连续低头时长，单位分钟 |
| static_minutes | int | 8 | 连续静止时长，单位分钟 |

---

### 8.5 健康状态字段

| 字段 | 类型 | 示例 | 含义 |
|---|---|---|---|
| sitting_minutes | int | 48 | 连续在座时间，单位分钟 |
| risk_level | string | warning | 风险等级 |
| health_status | string | posture_warning | 当前健康状态 |
| alert_count | int | 3 | 今日提醒次数 |
| health_advice | string | 建议起身活动 3 分钟 | 健康建议文本 |

---

### 8.6 设备状态字段

| 字段 | 类型 | 示例 | 含义 |
|---|---|---|---|
| fan_state | int | 1 | 风扇状态，1 开启，0 关闭 |
| led_state | int | 1 | LED 状态，1 开启，0 关闭 |
| buzzer_state | int | 0 | 蜂鸣器状态，1 开启，0 关闭 |

---

## 9. 状态枚举设计

### 9.1 posture_status 姿态状态

| 值 | 含义 | 小程序展示文案 |
|---|---|---|
| normal | 坐姿正常 | 坐姿正常 |
| head_down | 疑似低头 | 检测到低头趋势 |
| hunch_back | 疑似弯腰驼背 | 检测到前倾或驼背趋势 |
| lying_on_desk | 疑似伏案 | 疑似疲劳伏案 |
| long_static | 长时间静止 | 长时间未活动 |
| absent | 人不在桌前 | 当前离座 |
| unknown | 未知 | 暂无姿态数据 |

---

### 9.2 risk_level 风险等级

| 值 | 含义 | 小程序展示文案 |
|---|---|---|
| normal | 正常 | 状态正常 |
| attention | 注意 | 需要注意 |
| warning | 警告 | 健康提醒 |
| danger | 高风险 | 高风险提醒 |

---

### 9.3 health_status 健康状态

| 值 | 含义 | 小程序展示文案 |
|---|---|---|
| normal | 状态正常 | 当前状态良好 |
| absent | 用户离座 | 当前离座 |
| long_sitting | 久坐提醒 | 已连续学习较久 |
| posture_warning | 坐姿风险 | 坐姿需要调整 |
| lying_warning | 伏案提醒 | 疑似疲劳伏案 |
| temperature_high | 环境偏热 | 当前温度偏高 |
| high_risk | 高风险提醒 | 建议立即休息调整 |

---

## 10. 小程序展示字段映射

| 小程序展示项 | 对应字段 |
|---|---|
| 当前温度 | temperature |
| 当前湿度 | humidity |
| 是否在座 | is_sitting |
| PIR 状态 | pir |
| 当前姿态 | posture_status |
| 久坐时间 | sitting_minutes |
| 低头时间 | head_down_minutes |
| 静止时间 | static_minutes |
| 风扇状态 | fan_state |
| LED 状态 | led_state |
| 蜂鸣器状态 | buzzer_state |
| 今日提醒次数 | alert_count |
| 健康状态 | health_status |
| 风险等级 | risk_level |
| 健康建议 | health_advice |
| 更新时间 | timestamp |

---

## 11. 小程序页面建议

### 11.1 首页：健康总览

展示字段：

```text
health_status
risk_level
is_sitting
sitting_minutes
posture_status
health_advice
timestamp
```

页面示例：

```text
智能健康桌面管家

当前状态：坐姿风险提醒
风险等级：warning
是否在座：是
连续在座：48 分钟
当前姿态：检测到低头趋势

健康建议：
你已经连续学习 48 分钟，并且有低头趋势。建议起身活动 3 分钟，放松肩颈。

最近更新：2026-05-28 15:30:20
```

---

### 11.2 环境页面

展示字段：

```text
temperature
humidity
fan_state
```

页面示例：

```text
当前温度：29.2℃
当前湿度：62%
风扇状态：开启
```

---

### 11.3 设备页面

展示字段：

```text
fan_state
led_state
buzzer_state
timestamp
```

页面示例：

```text
风扇：开启
LED：开启
蜂鸣器：关闭
最近更新：2026-05-28 15:30:20
```

---

### 11.4 历史 / 统计页面

可展示：

```text
今日提醒次数
今日累计久坐时间
今日累计低头时间
历史健康建议
```

第一版可以先不做复杂图表，后续再拓展。

---

## 12. 大语言模型健康建议字段

### 12.1 health_advice

`health_advice` 是小程序展示的健康建议文本，来自：

1. 大语言模型 API 生成。
2. 如果大模型调用失败，则使用本地规则兜底建议。

示例：

```text
你已经连续学习 48 分钟，并且有低头趋势。建议起身活动 3 分钟，放松肩颈。
```

### 12.2 voice_text

如果后续加入语音播报，可以增加字段：

```json
{
  "voice_text": "你已经学习快一小时啦，建议站起来活动一下，放松肩颈。"
}
```

第一版可选，不作为必须字段。

---

## 13. 上传触发规则

### 13.1 定时上传

每隔 3~5 秒上传一次完整状态数据。

伪代码：

```python
if now - last_upload_time >= UPLOAD_INTERVAL:
    upload_status()
```

### 13.2 事件上传

以下事件发生时立即上传：

1. `is_sitting` 状态变化。
2. `posture_status` 状态变化。
3. `risk_level` 状态变化。
4. `fan_state` 状态变化。
5. `led_state` 状态变化。
6. `buzzer_state` 状态变化。
7. 生成新的 `health_advice`。

---

## 14. 数据有效性规则

### 14.1 温度范围

建议有效范围：

```text
-10℃ <= temperature <= 60℃
```

超出范围认为传感器异常。

### 14.2 湿度范围

建议有效范围：

```text
0% <= humidity <= 100%
```

超出范围认为传感器异常。

### 14.3 布尔字段

以下字段必须为布尔值：

```text
person_detected
is_sitting
pose_detected
head_down
hunch_back
lying_on_desk
long_static
```

### 14.4 状态字段

以下字段必须属于枚举范围：

```text
posture_status
risk_level
health_status
```

如果无法判断，使用：

```text
unknown
```

---

## 15. 异常处理

### 15.1 MQTT 连接失败

处理方式：

1. 写入本地日志。
2. 进入重连流程。
3. 继续保留本地状态。
4. 不影响 Arduino 控制逻辑。

### 15.2 上传失败

处理方式：

1. 记录失败数据。
2. 可保存在本地缓存队列。
3. 下次连接恢复后再尝试上传。
4. 小程序暂时显示上一条有效数据。

### 15.3 大模型建议为空

处理方式：

1. 使用本地规则生成 `health_advice`。
2. 上传兜底建议。
3. 记录日志，方便调试。

---

## 16. 本地日志建议

Python 端建议保存上传日志：

```text
logs/upload.log
```

日志示例：

```text
[2026-05-28 15:30:20] MQTT upload success: health_status=posture_warning, risk_level=warning
[2026-05-28 15:35:20] MQTT upload failed: reconnecting...
```

---

## 17. 测试用例

### 17.1 正常状态上传

输入状态：

```json
{
  "temperature": 26.5,
  "humidity": 58,
  "is_sitting": true,
  "posture_status": "normal",
  "sitting_minutes": 15,
  "risk_level": "normal"
}
```

预期结果：

```text
小程序显示：状态正常，当前在座，坐姿正常。
```

---

### 17.2 久坐提醒上传

输入状态：

```json
{
  "temperature": 27.0,
  "humidity": 60,
  "is_sitting": true,
  "posture_status": "normal",
  "sitting_minutes": 45,
  "risk_level": "warning",
  "health_status": "long_sitting"
}
```

预期结果：

```text
小程序显示：已连续学习较久，建议休息。
LED 开启，蜂鸣器短暂提醒。
```

---

### 17.3 低头提醒上传

输入状态：

```json
{
  "temperature": 27.0,
  "humidity": 60,
  "is_sitting": true,
  "posture_status": "head_down",
  "head_down_minutes": 10,
  "risk_level": "attention",
  "health_status": "posture_warning"
}
```

预期结果：

```text
小程序显示：检测到低头趋势，建议调整坐姿。
```

---

### 17.4 温度偏高上传

输入状态：

```json
{
  "temperature": 29.2,
  "humidity": 62,
  "fan_state": 1,
  "risk_level": "attention",
  "health_status": "temperature_high"
}
```

预期结果：

```text
小程序显示：当前温度偏高，风扇已开启。
```

---

### 17.5 高风险状态上传

输入状态：

```json
{
  "temperature": 29.0,
  "humidity": 65,
  "is_sitting": true,
  "posture_status": "lying_on_desk",
  "sitting_minutes": 50,
  "risk_level": "danger",
  "health_status": "high_risk"
}
```

预期结果：

```text
小程序显示：高风险提醒，建议立即休息调整。
LED 开启，蜂鸣器提醒，大模型生成健康建议。
```

---

## 18. 第一版推荐字段清单

第一版开发必须实现以下字段：

```text
device_id
timestamp
temperature
humidity
pir
person_detected
is_sitting
posture_status
sitting_minutes
fan_state
led_state
buzzer_state
alert_count
risk_level
health_status
health_advice
```

姿态增强字段建议尽量实现：

```text
pose_detected
head_down
hunch_back
lying_on_desk
long_static
head_down_minutes
static_minutes
```

---

## 19. 当前版本结论

本协议作为 Python 边缘端、华为云和微信小程序之间的数据约定。

第一版建议采用：

```text
MQTT + 扁平 JSON 字段
```

原因：

1. Python 端容易生成。
2. 华为云属性模型容易配置。
3. 微信小程序容易读取和展示。
4. 调试简单，适合课程设计。
5. 后续可以扩展为历史数据统计和每日健康报告。

后续 `huawei_mqtt.py`、微信小程序页面和测试数据都按照本协议实现。
