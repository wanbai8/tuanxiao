# sx — 微信群消息智能分析与统计平台

> 版本：**0.2** 设计稿 · 2026-06-23  
> 参考场景：`👏云门苑土特产社区团购1️⃣群` 团品发布与接龙统计

---

## 1. 项目目标

将微信群聊天记录（以社区团购为主）**自动采集 → 结构化解析 → 持久化存储 → 小程序可视化统计与群发**，服务 **团长 / 合伙人** 多人协作使用。

| 能力 | 说明 |
|------|------|
| 群订阅 | 小程序按群名搜索并订阅，驱动本机采集 |
| 消息采集 | wechat-cli 增量拉取已订阅群消息 |
| 智能解析 | **本地大模型** + 规则引擎识别团品、接龙订单 |
| 统计查询 | 按群名、时间范围汇总订单，查看明细 |
| 明细治理 | 手动删除错误明细，触发重新生成统计表 |
| 导出 | 统计表导出 Excel / CSV |
| 群发 | 多选群名称，批量发送文字/图片消息 |
| 部署 | API 本机运行 + 内网穿透供小程序访问 |

**非目标（一期不做）**：支付、C 端团员下单、多机采集、SaaS 多租户隔离。

---

## 2. 用户与权限

### 2.1 角色

| 角色 | 说明 | 能力 |
|------|------|------|
| **超级管理员** | 首个注册用户 / 配置 `SUPER_ADMIN_OPENIDS` | 审核团长、管理全部群、系统配置 |
| **团长** | 社区团购负责人 | 订阅群、看统计、改明细、群发、导出 |
| **合伙人** | 协助运营的副账号 | 与团长相同（一期不区分；二期可按群授权） |

### 2.2 注册与审核

```
微信登录 → 提交昵称/手机号 → pending
超级管理员在小程序「用户审核」通过 → active
```

未审核用户只能看引导页，不能订阅群或发消息。

### 2.3 群访问控制

- 用户只能操作 **自己已订阅** 的群（`chat_subscriptions`）
- 统计、明细、导出、群发均校验 `user_id + chat_id` 订阅关系
- 超级管理员可查看全部已注册群

---

## 3. 系统架构（v0.2）

```mermaid
flowchart TB
  subgraph mac [Mac 本机]
  WX[微信客户端]
  CLI[wechat-cli 读库]
  MCP[wechat-mcp 发消息]
  OLL[Ollama 本地模型]
  end

  subgraph docker [Docker Compose]
  API[FastAPI :8080]
  PG[(PostgreSQL)]
  COL[collector 守护进程]
  ANA[analyzer worker]
  end

  subgraph tunnel [内网穿透]
  CF[Cloudflare Tunnel / frp]
  end

  MP[微信小程序<br/>团长/合伙人]

  WX --> CLI & MCP
  CLI --> COL
  COL --> PG
  PG --> ANA
  ANA --> OLL
  ANA --> PG
  API --> PG
  API --> MCP
  API --> ANA
  CF --> API
  MP --> CF
```

### 3.1 组件职责

| 组件 | 职责 |
|------|------|
| **collector** | 轮询已订阅群，`wechat-cli` 增量入库 |
| **analyzer** | 规则 + Ollama 解析，写 campaign/product/order_line |
| **api** | 鉴权、订阅、统计、明细 CRUD、群发任务、导出 |
| **wechat-mcp** | 群发执行器（UI 自动化发文字/图） |
| **Ollama** | 本地 LLM，`/api/chat` JSON 结构化输出 |

### 3.2 采集与发送通道

| 通道 | 读 | 写 | 说明 |
|------|----|----|------|
| wechat-cli | ✅ | ❌ | 主采集，稳定可回补 |
| wechat-mcp | 可选补漏 | ✅ 群发 | 发送必须走 MCP；需辅助功能权限 |

---

## 4. 技术选型

| 层级 | 选型 |
|------|------|
| 语言 | Python 3.12 |
| API | FastAPI |
| 数据库 | PostgreSQL 16 |
| ORM | SQLAlchemy 2 + Alembic |
| 任务队列 | **Redis + ARQ**（群发排队、解析异步、统计重建） |
| 本地 LLM | **Ollama**（推荐 `qwen2.5:7b-instruct` 或 `qwen2.5:14b`） |
| 内网穿透 | **Cloudflare Tunnel**（首选）或 frp |
| 小程序 | uni-app (Vue3) |
| 导出 | openpyxl（xlsx）+ csv stdlib |

```
~/source/sx/tuanxiao/
├── apps/
│   ├── mini/                 # 微信小程序（团长/合伙人）
│   ├── admin/                # PC 管理端（超管）
│   └── server/
│       ├── api/              # FastAPI
│       ├── collector/        # wechat-cli 采集
│       ├── analyzer/         # 规则 + Ollama
│       └── shared/           # ORM / Service
├── packages/shared/          # aliases.yaml 等
├── infra/                    # docker-compose + cloudflared
├── config/
└── docs/
```

> 完整三端目录树见 [DIRECTORY_STRUCTURE.md](./DIRECTORY_STRUCTURE.md)。

---

## 5. 核心业务流程

### 5.1 群订阅

```mermaid
sequenceDiagram
  participant U as 团长小程序
  participant API as sx-api
  participant CLI as wechat-cli
  participant COL as collector

  U->>API: GET /chats/available?q=云门苑
  API->>CLI: sessions --limit 200
  CLI-->>API: 会话列表
  API-->>U: 可订阅群名列表
  U->>API: POST /subscriptions {chat_names:[...]}
  API->>API: 写入 chat_subscriptions
  COL->>API: 读取 enabled 订阅
  COL->>CLI: new-messages / history
```

- 群名必须与微信左侧列表 **完全一致**（含 emoji）
- 订阅后 collector 自动纳入轮询；取消订阅停止采集（历史数据保留）
- 首次订阅可选「回补最近 N 天」

### 5.2 统计查询与重建

```mermaid
sequenceDiagram
  participant U as 团长
  participant API as sx-api
  participant PG as PostgreSQL

  U->>API: GET /stats/summary?chats=A,B&from=&to=
  API->>PG: 读 stat_snapshots 或实时聚合
  API-->>U: 统计表（按商品汇总）

  U->>API: GET /stats/orders?chats=A&from=&to= 明细
  U->>API: DELETE /order-lines/{id} 删除误识别
  API->>PG: soft_delete + audit_log
  U->>API: POST /stats/regenerate {chats,from,to}
  API->>PG: 重算 affected 范围快照
  API-->>U: 新统计表
```

**统计表粒度**（默认按商品汇总，可选按团员）：

| 群名 | 商品 | 规格 | 单价 | 数量 | 单位 | 下单人数 | 预估金额 |
|------|------|------|------|------|------|----------|----------|

### 5.3 批量群发

```mermaid
sequenceDiagram
  participant U as 团长
  participant API as sx-api
  participant Q as Redis 队列
  participant MCP as wechat-mcp

  U->>API: POST /broadcasts {chat_names[], text|image}
  API->>API: 校验订阅 + 频率限制
  API->>Q: 入队 broadcast_jobs
  loop 每群间隔 3-8s
    Q->>MCP: reply_to_messages_by_chat
    MCP-->>Q: 成功/失败
  end
  API-->>U: 任务进度 WebSocket / 轮询
```

- 单次最多选 **20 个群**（可配置）
- 群发间隔随机 3–8 秒，降低风控风险
- 完整审计日志：`who / when / chats / content_hash / result`

---

## 6. 数据模型（增补）

### 6.1 新增表

```mermaid
erDiagram
  users ||--o{ chat_subscriptions : subscribes
  users ||--o{ broadcast_jobs : creates
  chats ||--o{ chat_subscriptions : has
  chats ||--o{ stat_snapshots : aggregates
  order_lines ||--o{ order_line_audits : tracks

  users {
    uuid id PK
    string openid UK
    string role
    string status
    string display_name
    string phone
  }

  chat_subscriptions {
    uuid id PK
    uuid user_id FK
    uuid chat_id FK
    bool enabled
    int backfill_days
    timestamptz subscribed_at
  }

  stat_snapshots {
    uuid id PK
    uuid user_id FK
    uuid[] chat_ids
    date date_from
    date date_to
    string status
    jsonb summary_json
    timestamptz generated_at
  }

  broadcast_jobs {
    uuid id PK
    uuid user_id FK
    jsonb chat_ids
    string msg_type
    text content
    string status
    jsonb results
  }

  order_line_audits {
    bigint id PK
    uuid order_line_id FK
    uuid user_id FK
    string action
    jsonb before_after
    timestamptz created_at
  }
```

### 6.2 order_lines 增补字段

| 字段 | 说明 |
|------|------|
| `deleted_at` | 软删除，统计时排除 |
| `deleted_by` | 操作人 user_id |
| `delete_reason` | 可选备注 |
| `is_manual` | 是否人工补录 |

### 6.3 统计快照 `stat_snapshots`

- **生成时机**：查询时实时聚合（小数据量）或 `regenerate` 后写入快照（大数据量）
- **重建逻辑**：对指定 `chat_ids + date_range` 内 `deleted_at IS NULL` 的 order_lines 做 `GROUP BY product`
- 删除明细后 **必须** 调用 regenerate（或 API 自动触发）

---

## 7. 本地大模型（Ollama）

### 7.1 推荐配置

```yaml
# config/ollama.yaml
base_url: http://host.docker.internal:11434
model: qwen2.5:7b-instruct
temperature: 0.1
timeout_sec: 120
json_mode: true
```

| 场景 | 模型建议 | 说明 |
|------|----------|------|
| 公告解析 | qwen2.5:7b | 中文商品名、价格 emoji 友好 |
| 订单抽取 | qwen2.5:7b | 配合商品列表上下文 |
| 复杂歧义 | qwen2.5:14b | 可选升级，速度慢一倍 |

### 7.2 调用策略

```
规则高置信 (≥0.9) → 直接落库，不调 LLM
规则中置信 (0.5-0.9) → LLM 确认
规则低置信 (<0.5) → LLM 主解析
LLM 失败 / 超时 → 标记 needs_review，不阻塞入库
```

### 7.3 Ollama API 封装

```python
# packages/shared/llm_client.py
async def extract_structured(prompt: str, schema: dict) -> dict:
    """调用 Ollama /api/chat，format=json，Pydantic 校验"""
```

- Prompt 模板版本化：`packages/shared/prompts/announcement_v1.txt`
- 每次解析记录 `llm_trace`：model、prompt_hash、raw_response、latency_ms

---

## 8. API 设计（v0.2）

Base: `https://<tunnel-domain>/api/v1`  
鉴权：`Authorization: Bearer <jwt>`（微信 `code` 换取）

### 8.1 认证与用户

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/auth/wx-login` | `{code}` → JWT |
| GET | `/users/me` | 当前用户信息与角色 |
| GET | `/users/pending` | 待审核列表（超管） |
| PATCH | `/users/{id}/approve` | 审核通过/拒绝 |

### 8.2 群订阅

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/chats/available` | `?q=` 搜索本机微信会话，供选择订阅 |
| GET | `/subscriptions` | 我已订阅的群 |
| POST | `/subscriptions` | `{chat_names:[], backfill_days:7}` 批量订阅 |
| DELETE | `/subscriptions/{chat_id}` | 取消订阅 |

### 8.3 统计与明细

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/stats/summary` | `?chat_names=&from=&to=` 统计表 |
| GET | `/stats/orders` | 订单明细分页，同上筛选 |
| GET | `/stats/snapshots` | 历史快照列表 |
| POST | `/stats/regenerate` | `{chat_names,from,to}` 重建统计 |
| GET | `/stats/export` | `?format=xlsx\|csv&...` 导出文件流 |
| DELETE | `/order-lines/{id}` | 软删除明细 `{reason?}` |
| PATCH | `/order-lines/{id}` | 修正数量/商品/状态 |
| POST | `/order-lines` | 人工补录订单行 |

**统计查询示例**

```
GET /stats/summary?chat_names=👏云门苑土特产社区团购1️⃣群&from=2026-06-16&to=2026-06-23
```

```json
{
  "from": "2026-06-16",
  "to": "2026-06-23",
  "chats": ["👏云门苑土特产社区团购1️⃣群"],
  "generated_at": "2026-06-23T14:00:00+08:00",
  "rows": [
    {
      "chat_name": "👏云门苑土特产社区团购1️⃣群",
      "product_name": "冬瓜回饼",
      "spec": "500克/盒",
      "unit_price": 22.0,
      "total_qty": 28,
      "unit": "盒",
      "buyer_count": 19,
      "amount_est": 616.0
    }
  ],
  "totals": { "order_lines": 47, "buyers": 32, "amount_est": 1386.5 }
}
```

### 8.4 群发

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/broadcasts` | `{chat_names[], type:text\|image, content, image_url?}` |
| GET | `/broadcasts/{id}` | 任务状态与每群结果 |
| GET | `/broadcasts` | 历史群发记录 |

### 8.5 解析（管理）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/analyze/replay` | 对指定群+时间重新解析 |
| GET | `/analyze/queue` | 待复核 `needs_review` 列表 |

---

## 9. 微信小程序（团长端）

### 9.1 页面结构

| Tab | 页面 | 功能 |
|-----|------|------|
| 首页 | 工作台 | 已订阅群快捷入口、今日订单数、待复核数 |
| 统计 | 统计查询 | **多选群名** + 日期范围 → 统计表 |
| 统计 | 订单明细 | 筛选结果下的接龙列表，左滑删除 |
| 统计 | 导出 | 生成 Excel，「复制链接」或「分享到文件助手」 |
| 消息 | 群订阅 | 搜索群名、订阅/取消、回补天数 |
| 消息 | 批量群发 | **多选群** + 文字/图片 → 发送进度 |
| 我的 | 个人中心 | 审核状态、角色、隧道连通检测 |

### 9.2 关键交互

**群订阅页**
- 顶部搜索框调 `GET /chats/available?q=`
- 列表展示群名、是否已订阅、最近消息时间
- 支持勾选多个群一次性订阅

**统计页**
- 群选择器：已订阅群多选（chip 标签）
- 日期：快捷「今天 / 近7天 / 自定义」
- 表格展示汇总；点击商品行进入明细
- 明细页：删除 → 二次确认 → 自动提示「是否重新生成统计」

**群发页**
- 多选群（仅已订阅）
- 文字输入 / 选图上传
- 发送中展示每群 ✅❌ 状态

### 9.3 UI 气质

社区团购 B 端：暖橙主色、卡片化、数字醒目、表格可横向滚动。

---

## 10. 部署：本机 API + 内网穿透

### 10.1 拓扑

```
Mac 本机
├── 微信（登录）
├── Ollama（:11434）
├── wechat-cli / wechat-mcp
└── Docker Compose
    ├── postgres :5432
    ├── redis :6379
    ├── api :8080
    ├── collector
    └── analyzer-worker

cloudflared tunnel → https://sx.example.com → localhost:8080
```

### 10.2 Cloudflare Tunnel 配置示例

```yaml
# infra/cloudflared/config.yml
tunnel: <tunnel-id>
credentials-file: /etc/cloudflared/cert.json

ingress:
  - hostname: sx.example.com
    service: http://api:8080
  - service: http_status:404
```

### 10.3 微信小程序配置

| 配置项 | 值 |
|--------|-----|
| request 合法域名 | `sx.example.com` |
| uploadFile 合法域名 | 同上（群发图片） |
| 业务域名 | 若需 web-view 再配 |

### 10.4 本机前置条件

| 项 | 要求 |
|----|------|
| 微信 | 保持登录，Mac 不睡眠（或 caffeinate） |
| 辅助功能 | Cursor/终端 已授权（wechat-mcp 群发） |
| Ollama | `ollama pull qwen2.5:7b-instruct` |
| 隧道 | cloudflared 开机自启 |

---

## 11. 业务背景（消息解析规律）

> 详见 v0.1；云门苑群团品公告、接龙、数量解析规则不变。  
> 别名表：`packages/shared/aliases.yaml`

---

## 12. 实施路线图（更新）

### Phase 0 — 基础设施（2 天）
- [ ] docker-compose：postgres + redis + api 骨架
- [ ] Ollama 联通测试
- [ ] cloudflared 隧道 + 小程序合法域名

### Phase 1 — 订阅与采集（3 天）
- [ ] users / chat_subscriptions 表
- [ ] `GET /chats/available` + 订阅 API
- [ ] collector 按订阅轮询 + 云门苑 backfill

### Phase 2 — 解析 MVP（4 天）
- [ ] 规则引擎移植 + Ollama 公告/订单抽取
- [ ] order_lines 落库 + needs_review 队列

### Phase 3 — 统计与明细（4 天）
- [ ] `/stats/summary` `/stats/orders` 按群名+时间
- [ ] 软删除 + `/stats/regenerate`
- [ ] `/stats/export` xlsx/csv

### Phase 4 — 小程序（5 天）
- [ ] 登录审核、群订阅、统计、明细删除、导出
- [ ] 批量群发 + 进度展示

### Phase 5 — 加固（2 天）
- [ ] 群发频率限制、审计日志
- [ ] 隧道断连告警、采集心跳

---

## 13. 风险与合规

| 风险 | 缓解 |
|------|------|
| 群发触发微信风控 | 间隔发送、单日上限、人工确认 |
| 内网穿透不稳定 | 健康检查 + 小程序友好错误页 |
| 本地模型精度不足 | 规则兜底 + 人工删改重建 |
| 多人数据隔离 | 订阅校验；一期同机单租户 |
| 隐私 | 数据不出本机；导出带操作人水印 |

---

## 14. 验收标准

以云门苑群 `2026-06-16 ~ 06-23` 为基准：

1. 团长 A 订阅群后，5 分钟内可见新消息入库
2. 按群名+时间查统计，与手工脚本误差 ≤ 5%
3. 删除 3 条误识别明细后 regenerate，统计表同步更新
4. 导出 xlsx 含表头、汇总行、明细 sheet
5. 多选 3 个群群发文字，全部成功且有审计记录
6. 合伙人 B 审核通过后，只能看自己订阅的群

---

## 15. 待确认（可选）

| 项 | 默认方案 |
|----|----------|
| 隧道域名 | 你方 Cloudflare 账号下子域名 |
| 小程序 AppID | 需已有或使用测试号 |
| 群发每日上限 | 默认 50 条/账号 |
| 合伙人是否按群授权 | 一期不做，二期 `subscription_roles` |

确认后即可进入 **Phase 0** 脚手架实现。
