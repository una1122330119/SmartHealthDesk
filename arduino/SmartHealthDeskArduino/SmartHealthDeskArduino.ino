/*
  SmartHealthDesk Arduino v4 - DHT11 + Light Sensor + Fan PWM + LED

  本版本使用：
  1. DHT11 温湿度传感器
  2. 光强传感器 AO 模拟量
  3. 风扇 PWM 调速
  4. LED 控制

  控制逻辑：
  1. 风扇 FAN_LEVEL 由 Python 下发控制（0-3 档 PWM）。
  2. LIGHT_AUTO=1：LED 由光强自动控制；LIGHT_AUTO=0：LED 听 Python 下发。

  Arduino -> Python:
    TEMP:26.7,HUM:58.0,LIGHT:420,LIGHT_STATUS:normal,PIR:0,FAN:0,LED:1,BUZ:0

  Python -> Arduino:
    FAN_LEVEL:2,LIGHT_AUTO:0,LED:1
*/

#include <dht11.h>

// =========================
// 引脚配置
// =========================

#define DHT11_PIN 4

#define LIGHT_PIN A0

#define FAN_PIN 5
#define LED_PIN 6

// =========================
// 光强配置
// =========================

// 重要：不同光敏模块方向可能相反。
//
// 如果你的模块是：
//   越暗 LIGHT 越小，越亮 LIGHT 越大
// 就保持 true。
//
// 如果你的模块是：
//   越暗 LIGHT 越大，越亮 LIGHT 越小
// 就改成 false。
const bool LIGHT_DARK_IS_LOW = true;

// 当 LIGHT_DARK_IS_LOW = true 时：
//   LIGHT <= 350 认为太暗，开灯
//   LIGHT >= 600 认为够亮，关灯
//
// 当 LIGHT_DARK_IS_LOW = false 时：
//   LIGHT >= 600 认为太暗，开灯
//   LIGHT <= 350 认为够亮，关灯
const int LIGHT_DARK_THRESHOLD = 35;
const int LIGHT_BRIGHT_THRESHOLD = 70;

// =========================
// 全局变量
// =========================

dht11 DHT;

int fanLevel = 0;
int ledState = 0;
int lightAutoMode = 1;
int manualLedState = 0;

// 不使用 PIR 和蜂鸣器，保留占位字段是为了兼容 Python parser
const int pirPlaceholder = 0;
const int buzzerPlaceholder = 0;

float lastTemperature = 0.0;
float lastHumidity = 0.0;

int lightValue = 0;
String lightStatus = "unknown";

unsigned long lastSendTime = 0;
const unsigned long SEND_INTERVAL_MS = 1000;

void setup() {
  Serial.begin(9600);

  pinMode(FAN_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);

  digitalWrite(FAN_PIN, LOW);
  digitalWrite(LED_PIN, LOW);

  delay(1500);
}

void loop() {
  readCommandFromPython();

  unsigned long now = millis();
  if (now - lastSendTime >= SEND_INTERVAL_MS) {
    lastSendTime = now;

    readDHT11();
    readLightSensor();
    updateLedByLight();
    applyDeviceState();
    sendSensorData();
  }
}

void readCommandFromPython() {
  while (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd.length() == 0) {
      return;
    }

    fanLevel = readIntValue(cmd, "FAN_LEVEL", fanLevel);
    lightAutoMode = readIntValue(cmd, "LIGHT_AUTO", lightAutoMode);
    manualLedState = readIntValue(cmd, "LED", manualLedState);

    if (fanLevel < 0) fanLevel = 0;
    if (fanLevel > 3) fanLevel = 3;

    lightAutoMode = lightAutoMode == 0 ? 0 : 1;
    manualLedState = manualLedState == 0 ? 0 : 1;
  }
}

int readIntValue(String cmd, String key, int oldValue) {
  String pattern = key + ":";
  int start = cmd.indexOf(pattern);

  if (start < 0) {
    return oldValue;
  }

  start += pattern.length();
  int end = cmd.indexOf(",", start);

  if (end < 0) {
    end = cmd.length();
  }

  String valueText = cmd.substring(start, end);
  valueText.trim();

  if (valueText.length() == 0) {
    return oldValue;
  }

  return valueText.toInt();
}

void readDHT11() {
  int chk = DHT.read(DHT11_PIN);

  if (chk == DHTLIB_OK) {
    lastHumidity = DHT.humidity;
    lastTemperature = DHT.temperature;
  }
}

void readLightSensor() {
  lightValue = readLightAverage();

  if (LIGHT_DARK_IS_LOW) {
    if (lightValue <= LIGHT_DARK_THRESHOLD) {
      lightStatus = "dark";
    } else if (lightValue >= LIGHT_BRIGHT_THRESHOLD) {
      lightStatus = "bright";
    } else {
      lightStatus = "normal";
    }
  } else {
    if (lightValue >= LIGHT_BRIGHT_THRESHOLD) {
      lightStatus = "dark";
    } else if (lightValue <= LIGHT_DARK_THRESHOLD) {
      lightStatus = "bright";
    } else {
      lightStatus = "normal";
    }
  }
}

int readLightAverage() {
  long sum = 0;

  for (int i = 0; i < 10; i++) {
    sum += analogRead(LIGHT_PIN);
    delay(2);
  }

  return sum / 10;
}

void updateLedByLight() {
  // 手动模式：直接使用 Python 下发的 LED 状态
  if (lightAutoMode == 0) {
    ledState = manualLedState;
    return;
  }

  // 自动模式：回差控制，防止 LED 在临界值附近疯狂闪烁
  if (LIGHT_DARK_IS_LOW) {
    if (lightValue <= LIGHT_DARK_THRESHOLD) {
      ledState = 1;
    } else if (lightValue >= LIGHT_BRIGHT_THRESHOLD) {
      ledState = 0;
    }
  } else {
    if (lightValue >= LIGHT_BRIGHT_THRESHOLD) {
      ledState = 1;
    } else if (lightValue <= LIGHT_DARK_THRESHOLD) {
      ledState = 0;
    }
  }
}

void applyDeviceState() {
  int fanPwm = 0;

  if (fanLevel == 0) {
    fanPwm = 0;
  } else if (fanLevel == 1) {
    fanPwm = 100;
  } else if (fanLevel == 2) {
    fanPwm = 170;
  } else {
    fanPwm = 255;
  }

  analogWrite(FAN_PIN, fanPwm);
  digitalWrite(LED_PIN, ledState == 1 ? HIGH : LOW);
}

void sendSensorData() {
  Serial.print("TEMP:");
  Serial.print(lastTemperature, 1);

  Serial.print(",HUM:");
  Serial.print(lastHumidity, 1);

  Serial.print(",LIGHT:");
  Serial.print(lightValue);

  Serial.print(",LIGHT_STATUS:");
  Serial.print(lightStatus);

  // 占位字段：不接 PIR
  Serial.print(",PIR:");
  Serial.print(pirPlaceholder);

  Serial.print(",FAN:");
  Serial.print(fanLevel);

  Serial.print(",LED:");
  Serial.print(ledState);

  // 占位字段：不接蜂鸣器
  Serial.print(",BUZ:");
  Serial.println(buzzerPlaceholder);
}