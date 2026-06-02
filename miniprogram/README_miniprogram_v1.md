# 微信小程序页面示例 v1

把 `miniprogram/pages/index/` 里的三个文件复制到你的小程序：

```text
pages/index/index.js
pages/index/index.wxml
pages/index/index.wxss
```

并在 `app.json` 里确认：

```json
{
  "pages": [
    "pages/index/index"
  ]
}
```

本地调试时，微信开发者工具需要勾选：

```text
详情 -> 本地设置 -> 不校验合法域名、web-view、TLS 版本以及 HTTPS 证书
```

正式部署时需要把后端部署到 HTTPS 域名，并在微信公众平台配置 request 合法域名。
