# SmartHealthDesk 后端中转接口 v1

## 作用

这个后端负责：

```text
微信小程序 -> 后端接口 -> 华为云 IoTDA 设备影子 -> 返回最新健康状态
```

小程序前端不要保存华为云 AK/SK。

## 安装依赖

```powershell
cd C:\CPS\CPS\SmartHealthDesk\backend
pip install -r requirements.txt
```

## 配置 .env

```powershell
copy .env.example .env
```

然后编辑 `.env`：

```text
HUAWEICLOUD_SDK_AK=你的AK
HUAWEICLOUD_SDK_SK=你的SK
HUAWEICLOUD_PROJECT_ID=你的项目ID
HUAWEI_REGION_ID=cn-north-4
HUAWEI_IOTDA_ENDPOINT=你的应用侧HTTPS接入地址
HUAWEI_DEVICE_ID=你的完整设备ID
HUAWEI_SERVICE_ID=HealthDesk
```

注意：

```text
AK/SK 是华为云账号或 IAM 用户的访问密钥，不是设备密钥，也不是 MQTT password。
Endpoint 是应用侧 HTTPS 接入地址，不是 MQTT hostname。
```

## 启动

```powershell
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

浏览器测试：

```text
http://127.0.0.1:8000/healthz
http://127.0.0.1:8000/api/healthdesk/latest
```

## 如果暂时不想配 AK/SK

在 `.env` 里改：

```text
USE_MOCK_SHADOW=true
```

这样后端会返回模拟数据，方便先开发小程序页面。

## 常见错误

1. 后端配置缺失：`.env` 没填完整。
2. 401/403：AK/SK、Project ID 或 IAM 权限不对。
3. 查不到设备：Device ID、region 或 endpoint 不对。
4. data 都是默认值：HUAWEI_SERVICE_ID 和产品模型服务 ID 不一致。
