# apps/server — 后端服务

Python 3.12 + FastAPI + PostgreSQL + Alembic。

## 子包

| 目录 | 说明 |
|------|------|
| `api/` | HTTP 服务（uvicorn :8080） |
| `shared/` | ORM、Schema、SettingsService |
| `collector/` | 消息采集（待实现） |
| `analyzer/` | 解析 worker（待实现） |
| `alembic/` | 数据库迁移 |

## 快速开始

```bash
# 项目根目录
./scripts/dev-init.sh

cd apps/server
source .venv/bin/activate
uvicorn api.main:app --reload --port 8080
```

## 配置管理 API

请求头：`X-Admin-Token: <config/.env 中 ADMIN_TOKEN>`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/api/v1/admin/settings/schema` | 配置字段定义 |
| GET | `/api/v1/admin/settings` | 全部配置（密钥脱敏） |
| GET | `/api/v1/admin/settings/{group}` | 单组：`wechat_mini` `wechat_pay` `app` `ollama` |
| PUT | `/api/v1/admin/settings/{group}` | 更新，`{"values":{"app_id":"wx..."}}` |

密钥字段 PUT 时留空表示不修改。

### 配置组

- **wechat_mini** — `app_id`, `app_secret`
- **wechat_pay** — `enabled`, `mch_id`, `api_v3_key`, `cert_serial_no`, `private_key`, `notify_url`
- **app** — `tunnel_public_url`, `super_admin_openids`, `jwt_expire_hours`
- **ollama** — `base_url`, `model`

## 迁移

```bash
cd apps/server && .venv/bin/alembic upgrade head
```

