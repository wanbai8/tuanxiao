# config

运行时配置目录。

| 文件 | 说明 |
|------|------|
| `.env.example` | 环境变量模板，复制为 `.env` |
| `settings.example.yaml` | 非敏感默认值参考（业务配置以数据库 `system_settings` 为准） |

**敏感业务配置**（小程序 AppID/Secret、微信支付密钥等）通过管理端 API 写入数据库，不在 `.env` 中存放。

```bash
cp .env.example .env
```
