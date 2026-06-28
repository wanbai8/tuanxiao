# apps/server — 后端服务

Python 3.12 + FastAPI + PostgreSQL + Alembic。

## 子包

| 目录 | 说明 |
|------|------|
| `api/` | HTTP 服务（uvicorn :8088） |
| `shared/` | ORM、Schema、SettingsService |
| `collector/` | wechat-cli 采集 → `msg_messages` |
| `analyzer/` | 规则 + Cursor 解析 → `order_lines` |
| `alembic/` | 数据库迁移 |

## 快速开始

```bash
# 项目根目录
./scripts/dev-init.sh

cd apps/server
source .venv/bin/activate
uvicorn api.main:app --reload --port 8088
```

## 配置管理 API

请求头：`Authorization: Bearer <jwt>`（`POST /api/v1/admin/auth/login` 获取）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/api/v1/admin/settings/schema` | 配置字段定义 |
| GET | `/api/v1/admin/settings` | 全部配置（密钥脱敏） |
| GET | `/api/v1/admin/settings/{group}` | 单组：`wechat_mini` `wechat_pay` `app` `ollama` `cursor_agent` |
| PUT | `/api/v1/admin/settings/{group}` | 更新，`{"values":{"app_id":"wx..."}}` |

密钥字段 PUT 时留空表示不修改。

### 配置组

- **wechat_mini** — `app_id`, `app_secret`
- **wechat_pay** — `enabled`, `mch_id`, `api_v3_key`, `cert_serial_no`, `private_key`, `notify_url`
- **app** — `tunnel_public_url`, `super_admin_openids`, `jwt_expire_hours`, `trial_days`
- **ollama** — `base_url`, `model`（可选，旧方案）
- **cursor_agent** — `enabled`, `model`, `workspace_path`；**API Key 放 `config/.env` → `CURSOR_API_KEY`**

### Cursor Agent 解析

1. 在 [Cursor Dashboard → Integrations](https://cursor.com/dashboard/integrations) 创建 User API Key
2. 写入 `config/.env`：`CURSOR_API_KEY=cursor_...`
3. 安装依赖：`cd apps/server && uv pip install -e .`
4. 管理端 **系统状态** 页查看 Cursor Agent 探活
5. 代码入口：`analyzer.llm.analyze_message(db, "接龙消息文本", "昵称")`

## 数据库

表结构与 ER 图见 [docs/DATABASE.md](../../docs/DATABASE.md)。

## 采集与解析闭环

解析策略：**规则优先 → LLM 兜底 → PC 复核**；统计仅含 `auto_ok`/`approved` 订单行。详见 [docs/PARSE_TRUST.md](../../docs/PARSE_TRUST.md)。

依赖 **r266-tech/wechat-cli** 或 **wechat-kit**（推荐）：

```bash
# wechat-kit（读库 + RPA 发消息 + :8765 外部 API）
cd ../../../wechat-kit && bash scripts/install.sh
cd ../tuanxiao/apps/server && pip install -e . -e ../../../wechat-kit

# 或仅 r266 wechat-cli
curl -fsSL https://raw.githubusercontent.com/r266-tech/wechat-cli/main/scripts/install-release.sh | zsh
~/.local/share/wechat-cli/wxkey bootstrap
bash scripts/wechat-cli-smoke.sh
```

群发依赖同级目录 **[wechat-kit](../../wechat-kit)**（`pip install -e` 已写入 `pyproject.toml`；CLI 安装见 `wechat-kit/scripts/install.sh`）。

**WechatKit 远程桥（推荐）**：在管理端 **系统配置** 填写，无需改 `.env`：

1. **应用** 组 → `公网访问地址`（Cloudflare Tunnel HTTPS 根地址）
2. **WechatKit** 组 → 开启「启用 WechatKit 远程桥」，填入 Mac 局域网地址与 API 密钥
3. 保存后点 **同步 Webhook 订阅**；用户在小程序订阅群后会自动更新群列表

详见 `../wechat-kit/docs/external-api.md`。

```bash
# 项目根目录 — 采集 + 解析一轮
npm run pipeline:once

# 守护进程：新消息自动采集并解读（推荐）
npm run pipeline:daemon
# 可选：PIPELINE_INTERVAL=30 npm run pipeline:daemon
# 可选：npm run pipeline:daemon -- --no-llm

# 或分步守护
cd apps/server && python -m collector.main --interval 120
cd apps/server && python -m analyzer.main --interval 60

# 统一 worker（等同 pipeline:daemon）
cd apps/server && python -m worker.main --interval 60
```

## 迁移

```bash
cd apps/server && .venv/bin/alembic upgrade head
```

