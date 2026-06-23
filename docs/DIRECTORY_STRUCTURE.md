# tuanxiao 工程目录规划

> 路径：`~/source/sx/tuanxiao/`  
> 三端：**小程序** `apps/mini` · **服务端** `apps/server` · **PC 管理端** `apps/admin`

---

## 1. 总览

```
tuanxiao/
├── apps/
│   ├── mini/              # 微信小程序（团长 / 合伙人）
│   ├── admin/             # PC 管理端（超级管理员）
│   └── server/            # 后端（API + 采集 + 解析）
├── packages/
│   └── shared/            # 跨端共享配置与契约
├── config/                # 运行配置（不入库敏感项）
├── infra/                 # Docker、隧道、部署
├── scripts/               # 运维与回补脚本
├── assets/                # 设计资源
└── docs/                  # 设计文档
```

| 端 | 目录 | 技术栈 | 使用者 |
|----|------|--------|--------|
| 小程序 | `apps/mini` | uni-app + Vue3 + Pinia | 团长、合伙人 |
| PC 管理端 | `apps/admin` | Vue3 + Vite + Element Plus | 超级管理员 |
| 服务端 | `apps/server` | Python 3.12 + FastAPI + SQLAlchemy | 本机 Docker |

三端共用同一套 REST API（`apps/server/api`），管理端与小程序按角色鉴权分流。

---

## 2. 小程序 `apps/mini`

**定位**：移动端工作台——订阅群、查统计、改明细、导出、群发。

```
apps/mini/
├── package.json
├── vite.config.ts
├── tsconfig.json
├── index.html
├── README.md
│
└── src/
    ├── App.vue
    ├── main.ts
    ├── manifest.json          # 微信小程序 appid、权限
    ├── pages.json             # 页面路由 + TabBar
    ├── uni.scss               # uni 全局样式变量
    │
    ├── styles/
    │   ├── tokens.scss        # 奢华金 Design Tokens
    │   └── common.scss
    │
    ├── api/                   # 接口封装（对接 server/api）
    │   ├── http.ts            # 请求基类、JWT、隧道域名
    │   ├── auth.ts
    │   ├── subscription.ts
    │   ├── stats.ts
    │   ├── order-line.ts
    │   ├── broadcast.ts
    │   └── export.ts
    │
    ├── stores/                # Pinia
    │   ├── user.ts
    │   ├── subscription.ts
    │   └── stats-filter.ts    # 群多选 + 日期范围缓存
    │
    ├── utils/
    │   ├── date.ts
    │   ├── format.ts
    │   └── download.ts        # 导出文件 wx.downloadFile
    │
    ├── components/
    │   ├── ChatChipSelect.vue # 群名多选 chip
    │   ├── DateRangePicker.vue
    │   ├── StatsTable.vue
    │   ├── OrderLineCard.vue
    │   ├── EmptyState.vue
    │   └── RegenerateBanner.vue
    │
    └── pages/
        ├── auth/
        │   ├── login.vue              # 微信授权
        │   └── pending.vue            # 等待审核
        │
        ├── home/
        │   └── index.vue              # Tab-首页 工作台
        │
        ├── subscription/
        │   ├── search.vue             # 搜索可订阅群
        │   └── list.vue               # 我的订阅
        │
        ├── broadcast/
        │   ├── compose.vue            # 多选群 + 文字/图
        │   ├── progress.vue           # 发送进度
        │   └── history.vue
        │
        ├── stats/
        │   ├── query.vue              # Tab-统计 筛选 + 汇总表
        │   ├── orders.vue             # 订单明细
        │   ├── order-edit.vue         # 编辑/补录
        │   └── export.vue
        │
        └── mine/
            ├── index.vue              # Tab-我的
            └── guide.vue              # 使用说明
```

### TabBar 与页面对照

| Tab | 路径 | 页面 |
|-----|------|------|
| 首页 | `pages/home/index` | 工作台 |
| 统计 | `pages/stats/query` | 统计查询（默认页） |
| 消息 | `pages/subscription/list` | 订阅管理（入口进群发） |
| 我的 | `pages/mine/index` | 个人中心 |

### 主题色（`styles/tokens.scss`）

```scss
$color-primary: #C58E4B;
$color-text: #444444;
$color-danger: #D81E1E;
$color-bg: #F5F5F5;
```

---

## 3. PC 管理端 `apps/admin`

**定位**：超级管理员桌面后台——用户审核、全局监控、解析复核、系统配置。  
**不做**：日常接龙统计（留给小程序）；管理端侧重「治理与运维」。

```
apps/admin/
├── package.json
├── vite.config.ts
├── tsconfig.json
├── index.html
├── README.md
│
├── public/
│   └── favicon.ico
│
└── src/
    ├── main.ts
    ├── App.vue
    │
    ├── styles/
    │   ├── tokens.css         # 与小程序同色板
    │   └── element-override.scss
    │
    ├── api/                   # 同 mini，部分管理专属接口
    │   ├── http.ts
    │   ├── auth.ts            # 管理员登录（账号密码或微信扫码二期）
    │   ├── users.ts
    │   ├── chats.ts
    │   ├── analyze.ts
    │   ├── broadcasts.ts
    │   └── system.ts
    │
    ├── router/
    │   └── index.ts
    │
    ├── stores/
    │   ├── user.ts
    │   └── app.ts
    │
    ├── layouts/
    │   ├── DefaultLayout.vue  # 侧栏 + 顶栏
    │   └── BlankLayout.vue
    │
    ├── components/
    │   ├── PageHeader.vue
    │   └── StatusTag.vue
    │
    └── views/
        ├── login/
        │   └── Index.vue
        │
        ├── dashboard/
        │   └── Index.vue      # 采集心跳、今日解析量、待复核数
        │
        ├── users/
        │   ├── PendingList.vue    # 待审核团长/合伙人
        │   └── UserList.vue       # 全部用户
        │
        ├── chats/
        │   ├── ChatList.vue       # 全站已注册群
        │   └── SubscriptionOverview.vue  # 谁订阅了哪些群
        │
        ├── analyze/
        │   ├── ReviewQueue.vue    # needs_review 消息队列
        │   └── ReplayTool.vue     # 指定群+时间重新解析
        │
        ├── broadcasts/
        │   └── AuditLog.vue       # 群发审计（谁、何时、哪些群）
        │
        ├── stats/
        │   └── GlobalStats.vue    # 只读全局统计（运维视角）
        │
        └── system/
            ├── OllamaConfig.vue   # 模型地址、模型名
            ├── TunnelStatus.vue   # 内网穿透连通
            ├── CollectorStatus.vue
            └── AliasesEditor.vue  # 在线编辑 aliases.yaml
```

### 路由规划

| 路径 | 视图 | 说明 |
|------|------|------|
| `/login` | login | 管理端登录 |
| `/dashboard` | dashboard | 运维总览 |
| `/users/pending` | users | 审核团长 |
| `/chats` | chats | 群与订阅 |
| `/analyze/review` | analyze | 解析复核 |
| `/broadcasts` | broadcasts | 群发审计 |
| `/system/*` | system | 系统配置 |

### 鉴权

- 一期：环境变量 `ADMIN_TOKEN` 或固定账号密码 + JWT
- 二期：与小程序共用用户表，仅 `role=super_admin` 可登录管理端

---

## 4. 服务端 `apps/server`

**定位**：本机运行的后端单体仓库，拆为三个可独立启动的 Python 包，共享 `shared` 层。

```
apps/server/
├── pyproject.toml             # 工作区根依赖
├── README.md
├── alembic/                   # 数据库迁移
│   ├── alembic.ini
│   └── versions/
│
├── shared/                    # 三进程共享
│   ├── db/
│   │   ├── session.py
│   │   └── base.py
│   ├── models/                # SQLAlchemy ORM
│   │   ├── user.py
│   │   ├── chat.py
│   │   ├── message.py
│   │   ├── campaign.py
│   │   ├── product.py
│   │   ├── order_line.py
│   │   ├── subscription.py
│   │   ├── broadcast.py
│   │   └── stat_snapshot.py
│   ├── schemas/               # Pydantic DTO
│   │   ├── auth.py
│   │   ├── stats.py
│   │   ├── subscription.py
│   │   └── broadcast.py
│   ├── services/
│   │   ├── stats_service.py   # 汇总 / regenerate / export
│   │   ├── subscription_service.py
│   │   ├── broadcast_service.py
│   │   └── wx_auth_service.py
│   ├── config.py
│   └── constants.py
│
├── api/                       # HTTP 服务 — uvicorn
│   ├── README.md
│   ├── main.py
│   ├── deps.py                # JWT、当前用户、订阅校验
│   ├── routers/
│   │   ├── health.py
│   │   ├── auth.py
│   │   ├── users.py           # 含审核（管理端 + 小程序超管）
│   │   ├── chats.py           # available / 群元数据
│   │   ├── subscriptions.py
│   │   ├── stats.py           # summary / orders / regenerate / export
│   │   ├── order_lines.py
│   │   ├── broadcasts.py
│   │   └── admin/             # 管理端专属
│   │       ├── system.py
│   │       ├── analyze.py
│   │       └── audit.py
│   └── middleware/
│       └── cors.py
│
├── collector/                 # 采集守护 — 独立进程
│   ├── README.md
│   ├── main.py
│   ├── scheduler.py           # APScheduler 轮询
│   ├── adapters/
│   │   ├── wechat_cli.py      # history / new-messages / sessions
│   │   └── wechat_mcp.py      # 可选补漏
│   ├── normalizer.py          # 消息归一化、去重
│   └── cursor_store.py        # sync_cursors 读写
│
└── analyzer/                  # 解析 worker — ARQ / 独立进程
    ├── README.md
    ├── worker.py
    ├── pipeline.py
    ├── rules/
    │   ├── classifier.py      # 消息类型分类
    │   ├── qty_parser.py
    │   ├── product_matcher.py
    │   └── campaign_window.py
    ├── llm/
    │   ├── ollama_client.py
    │   └── prompts/
    │       ├── announcement.txt
    │       └── order.txt
    └── tasks/
        ├── parse_message.py
        └── rebuild_stats.py
```

### 进程与端口

| 进程 | 启动命令（规划） | 端口 / 说明 |
|------|------------------|-------------|
| api | `uvicorn api.main:app` | `:8088` |
| collector | `python -m collector.main` | 无端口，读 wechat-cli |
| analyzer | `arq analyzer.worker.WorkerSettings` | Redis 队列消费 |
| postgres | docker | `:5432` |
| redis | docker | `:6379` |
| ollama | 宿主机 | `:11434` |

### API 路由前缀

```
/api/v1/...          # 小程序 + 通用
/api/v1/admin/...    # PC 管理端（需 super_admin）
/health              # 连通检测
```

---

## 5. 跨端共享 `packages/shared`

```
packages/shared/
├── aliases.yaml               # 商品别名（已有）
├── README.md
└── openapi/                   # 可选：由 server 导出，前端 codegen
    └── tuanxiao.yaml
```

- **aliases.yaml**：server `analyzer/rules` 与管理端 `AliasesEditor` 共用
- 前端 `api/*.ts` 路径与 `PROJECT_DESIGN.md` v0.2 接口表一致

---

## 6. 配置与基础设施

```
config/
├── settings.example.yaml      # 复制为 settings.yaml
├── ollama.example.yaml
└── chats.example.yaml

infra/
├── docker-compose.yml         # postgres + redis + api + collector + analyzer
├── cloudflared/
│   └── config.example.yml
└── README.md

scripts/
├── backfill_yunmenyuan.py
├── dev-up.sh                  # 一键本地启动
└── export-openapi.sh
```

---

## 7. 三端职责边界

| 功能 | 小程序 | PC 管理端 | 服务端 |
|------|--------|-----------|--------|
| 微信登录 | ✅ | — | 签发 JWT |
| 群订阅 | ✅ | 只读总览 | collector 驱动 |
| 统计查询 | ✅ | 只读全局 | stats_service |
| 明细删改 | ✅ | — | order_lines API |
| 导出 | ✅ | 可选 | xlsx 流 |
| 群发 | ✅ | 审计查看 | broadcast + MCP |
| 用户审核 | 超管小程序 Tab | ✅ 主战场 | users API |
| 解析复核 | — | ✅ | analyze admin |
| 系统配置 | — | ✅ | admin/system |
| 别名表编辑 | — | ✅ | 写回 yaml + 热加载 |

---

## 8. 推荐实现顺序

1. `apps/server/shared` + `api` 骨架 + `infra/docker-compose`
2. `apps/mini` 登录 + 订阅 + 统计（核心闭环）
3. `apps/server/collector` + `analyzer` 规则 MVP
4. `apps/admin` 用户审核 + 复核队列
5. 小程序群发 + 管理端审计

---

## 9. 本地开发命令（规划）

```bash
# 基础设施
docker compose -f infra/docker-compose.yml up -d

# 服务端
cd apps/server && uvicorn api.main:app --reload --port 8088
python -m collector.main
arq analyzer.worker.WorkerSettings

# PC 管理端
cd apps/admin && pnpm dev    # :5173

# 小程序
cd apps/mini && pnpm dev:mp-weixin
```

访问关系：

```
apps/admin  ──HTTP──►  api:8088  ◄──HTTP──  apps/mini（经隧道 HTTPS）
apps/server/collector ──► wechat-cli（宿主机）
apps/server/analyzer  ──► Ollama（宿主机 :11434）
```
