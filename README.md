# tuanxiao（团效助手）

> 路径：`~/source/sx/tuanxiao/`  
> 父目录 `~/source/sx/` 为项目容器，本目录为实际工程仓库。

# sx — 微信群消息智能分析与统计

面向 **团长 / 合伙人** 的微信群运营工具：订阅群消息、本地大模型解析接龙订单、统计查询与导出、多群批量群发。

**参考场景**：`👏云门苑土特产社区团购1️⃣群`

## 文档

| 文档 | 说明 |
|------|------|
| [工程目录规划](docs/DIRECTORY_STRUCTURE.md) | **三端目录：mini / server / admin** |
| [项目设计 v0.2](docs/PROJECT_DESIGN.md) | 架构、数据模型、API、部署 |
| [小程序页面与提示词](docs/MINI_PAGES.md) | **15 页关系图、结构线框、逐页 UI 提示词** |
| [已安装 UI Skills](docs/SKILLS.md) | ui-craft、微信规范等 Skill 说明 |
| [小程序功能规格](docs/MINI_PROGRAM.md) | 功能与 API 索引 |

## 三端目录

```
apps/mini/     # 微信小程序（团长 / 合伙人）
apps/admin/    # PC 管理端（超级管理员）
apps/server/   # 后端 api + collector + analyzer
```

## 核心能力（v0.2）

- 小程序按 **群名订阅**，驱动本机 `wechat-cli` 采集
- **本地 Ollama** 解析团品公告与接龙订单
- 按 **群名 + 时间** 查统计表、订单明细
- **删除明细** → 重新生成统计表
- **导出** Excel / CSV
- **多选群批量群发**（wechat-kit / wechat-ops）
- API 本机 Docker + **内网穿透**（Cloudflare Tunnel）

## 技术栈

| 组件 | 技术 |
|------|------|
| 采集 | wechat-cli |
| 群发 | wechat-kit（wechat-ops） |
| LLM | Ollama（qwen2.5） |
| 后端 | Python 3.12 + FastAPI + Redis |
| 数据库 | PostgreSQL |
| 穿透 | Cloudflare Tunnel |
| 前端 | uni-app 微信小程序 |

## 目录结构

```
apps/mini/              # 小程序
apps/admin/             # PC 管理端
apps/server/api/        # HTTP API
apps/server/collector/  # 消息采集
apps/server/analyzer/   # 解析 worker
packages/shared/        # 别名表等跨端共享
infra/                  # Docker + 隧道
config/                 # 运行配置
scripts/                # 运维脚本
```

详见 [docs/DIRECTORY_STRUCTURE.md](docs/DIRECTORY_STRUCTURE.md)。

## 状态

**Phase 0 进行中** — 后端骨架 + 系统配置 API 已就绪。

### 已完成

- `apps/server` FastAPI + SQLAlchemy + Alembic
- `system_settings` 表 + 配置种子（微信小程/微信支付/应用/Ollama）
- 管理端配置 API：`/api/v1/admin/settings/*`
- `infra/docker-compose.yml`（Postgres + Redis + API）

### 本地启动

```bash
# 根目录
npm run init          # 首次
npm run docker:up     # Postgres + Redis
npm run server:dev    # API :8088
npm run admin:install && npm run admin:dev   # PC :5173
npm run dev           # API + Admin 一起起

# 小程序
npm run mini:install
npm run mini:dev
```

详见 [infra/README.md](infra/README.md)、[apps/server/README.md](apps/server/README.md)、[apps/mini/README.md](apps/mini/README.md)。
