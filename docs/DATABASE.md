# 数据库设计

> 项目：团效助手 · PostgreSQL 16  
> ORM：SQLAlchemy 2.x · 迁移：Alembic  
> 代码位置：`apps/server/shared/models/`  
> 表名常量：`apps/server/shared/db/tables.py`

---

## 1. 模块与表名前缀

各业务模块使用独立前缀，便于后续扩展新功能模块而不与现有表冲突。

| 前缀 | 模块 | 表名 |
|------|------|------|
| `auth_` | 用户与鉴权 | `auth_users`, `auth_admin_accounts` |
| `sys_` | 系统配置 | `sys_settings` |
| `chat_` | 群聊与订阅 | `chat_groups`, `chat_subscriptions` |
| `msg_` | 消息采集 | `msg_messages`, `msg_sync_cursors` |
| `camp_` | 团品活动 | `camp_campaigns`, `camp_products` |
| `order_` | 接龙订单 | `order_lines`, `order_audits` |
| `stat_` | 统计快照 | `stat_snapshots` |
| `bc_` | 批量群发 | `bc_jobs` |

新增模块示例：`pay_orders`（支付）、`notify_templates`（通知）等，与上述前缀互不干扰。

---

## 2. 总览

| 主线 | 核心表 | 说明 |
|------|--------|------|
| 用户与配置 | `auth_users`, `auth_admin_accounts`, `sys_settings` | 微信登录、PC 管理端、审核、系统配置 |
| 群与采集 | `chat_groups`, `chat_subscriptions`, `msg_messages`, `msg_sync_cursors` | 订阅驱动采集、消息去重入库 |
| 解析与订单 | `camp_campaigns`, `camp_products`, `order_lines`, `order_audits` | 团品活动、接龙明细、软删审计 |
| 统计与群发 | `stat_snapshots`, `bc_jobs` | 汇总快照、批量群发任务 |

---

## 3. ER 关系图

```mermaid
erDiagram
  auth_users ||--o{ chat_subscriptions : subscribes
  auth_users ||--o{ stat_snapshots : owns
  auth_users ||--o{ bc_jobs : creates
  auth_users ||--o{ order_audits : acts
  auth_users ||--o{ order_lines : soft_deletes

  chat_groups ||--o{ chat_subscriptions : has
  chat_groups ||--o{ msg_messages : contains
  chat_groups ||--o| msg_sync_cursors : tracks
  chat_groups ||--o{ camp_campaigns : runs
  chat_groups ||--o{ order_lines : aggregates

  msg_messages ||--o{ camp_campaigns : triggers
  msg_messages ||--o{ order_lines : sources

  camp_campaigns ||--o{ camp_products : lists
  camp_campaigns ||--o{ order_lines : groups

  camp_products ||--o{ order_lines : references

  order_lines ||--o{ order_audits : audited
```

---

## 4. 表结构

### 4.1 `auth_users`（迁移 002 → 005 重命名）

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| openid | varchar(128) UK | 微信小程序 openid |
| unionid | varchar(128) | 可选 |
| nickname | varchar(128) | 昵称 |
| avatar_url | varchar(512) | 头像 |
| phone | varchar(32) | 手机号 |
| role | varchar(32) | `leader` / `partner` / `super_admin` |
| status | varchar(32) | `active` / `rejected`（新用户注册即 `active`） |
| trial_ends_at | timestamptz | 试用截止；`NULL` 表示不限期（超管/已续费） |
| created_at / updated_at | timestamptz | |

### 4.2 `auth_admin_accounts`（迁移 003 → 005 重命名）

PC 管理端账号，与 `auth_users` 一对一绑定。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| username | varchar(64) UK | 登录名 |
| password_hash | varchar(255) | bcrypt 哈希 |
| user_id | uuid FK → auth_users UK | 关联用户 |
| is_active | boolean | 是否启用 |
| created_at / updated_at | timestamptz | |

### 4.3 `sys_settings`（迁移 001 → 005 重命名）

管理端配置组：微信小程/微信支付/应用/Ollama 等，密钥字段 Fernet 加密存储。

### 4.4 `chat_groups`

微信群元数据。**`name` 必须与微信会话列表显示名完全一致**（含 emoji），全局唯一。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| name | varchar(512) UK | 群显示名 |
| external_key | varchar(256) | wechat-cli 会话标识 |
| last_message_at | timestamptz | 最近消息时间 |
| last_message_preview | text | 摘要 |
| created_at / updated_at | timestamptz | |

**索引**：`name`, `external_key`

### 4.5 `chat_subscriptions`

用户订阅关系；collector 仅轮询 `enabled = true` 的记录。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| user_id | uuid FK → auth_users | |
| chat_id | uuid FK → chat_groups | |
| enabled | boolean | 是否采集中 |
| backfill_days | int | 首次订阅回补天数，默认 7 |
| subscribed_at | timestamptz | |
| updated_at | timestamptz | |

**约束**：`UNIQUE(user_id, chat_id)`  
**索引**：`user_id`, `chat_id`, 部分索引 `enabled WHERE enabled = true`

### 4.6 `msg_messages`

采集入库的原始消息，按 `(chat_id, external_msg_id)` 去重。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| chat_id | uuid FK | |
| external_msg_id | varchar(128) | 外部消息 ID |
| sender_nickname | varchar(128) | 发送者昵称 |
| sender_external_id | varchar(128) | 可选 |
| msg_type | varchar(32) | `text` / `image` / … |
| content | text | 正文 |
| raw_payload | jsonb | 原始载荷 |
| parse_status | varchar(32) | `pending` / `parsed` / `skipped` / `failed` |
| sent_at | timestamptz | 消息发送时间 |
| created_at | timestamptz | 入库时间 |

**索引**：`(chat_id, sent_at)`, `parse_status`

### 4.7 `msg_sync_cursors`

每个群一条采集游标记录。

| 列 | 类型 | 说明 |
|----|------|------|
| chat_id | uuid PK FK | |
| cursor_value | varchar(256) | 增量游标 |
| last_synced_at | timestamptz | |
| updated_at | timestamptz | |

### 4.8 `camp_campaigns`

一次团品接龙活动窗口。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| chat_id | uuid FK | |
| source_message_id | uuid FK → msg_messages | 触发公告 |
| title | varchar(256) | |
| announcement | text | 团品公告原文 |
| status | varchar(32) | `active` / `closed` |
| started_at / ended_at | timestamptz | |
| created_at | timestamptz | |

### 4.9 `camp_products`

活动下的商品清单。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| campaign_id | uuid FK | |
| name | varchar(256) | 商品名 |
| spec | varchar(128) | 规格 |
| unit_price | numeric(12,2) | 单价 |
| unit | varchar(32) | 单位 |
| sort_order | int | 排序 |
| created_at | timestamptz | |

### 4.10 `order_lines`

解析或人工补录的接龙订单行，统计时排除 `deleted_at IS NOT NULL`。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| chat_id | uuid FK | |
| campaign_id | uuid FK | 可空 |
| product_id | uuid FK | 可空 |
| message_id | uuid FK | 来源消息，可空（补录） |
| buyer_nickname | varchar(128) | 团员昵称 |
| product_name | varchar(256) | 冗余商品名 |
| spec | varchar(128) | |
| unit_price | numeric(12,2) | |
| quantity | int | |
| unit | varchar(32) | |
| amount_est | numeric(12,2) | 预估金额 |
| raw_text | text | 原文引用 |
| confidence | varchar(16) | `high` / `medium` / `low` / `review` |
| needs_review | boolean | 待复核队列（与 review_status 双写） |
| parse_source | varchar(16) | `rule` / `llm` / `manual` |
| review_status | varchar(16) | `auto_ok` / `pending` / `approved` / `rejected` |
| catalog_id | uuid FK | 产品库（catalog_products） |
| match_note | text | 匹配说明 |
| is_manual | boolean | 人工补录 |
| deleted_at | timestamptz | 软删除时间 |
| deleted_by | uuid FK → auth_users | |
| delete_reason | text | |
| message_at | timestamptz | 接龙消息时间 |
| created_at / updated_at | timestamptz | |

**索引**：
- `(chat_id, message_at)` — 明细列表、时间筛选
- 部分索引 `(chat_id, message_at) WHERE deleted_at IS NULL` — 统计聚合
- `needs_review`, `confidence` — 复核队列

### 4.11 `order_audits`

明细增删改审计日志。

| 列 | 类型 | 说明 |
|----|------|------|
| id | bigserial PK | |
| order_line_id | uuid FK | |
| user_id | uuid FK | 操作人 |
| action | varchar(32) | `create` / `update` / `delete` |
| before_after | jsonb | 变更前后快照 |
| created_at | timestamptz | |

### 4.12 `stat_snapshots`

统计汇总快照。删除明细后标记 `stale`，`regenerate` 后写 `fresh`。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| user_id | uuid FK | |
| chat_ids | uuid[] | 参与统计的群 |
| date_from / date_to | date | 时间范围 |
| status | varchar(32) | `fresh` / `stale` / `regenerating` |
| summary_json | jsonb | 汇总表 JSON |
| generated_at | timestamptz | |

**索引**：`(user_id, date_from, date_to)`

### 4.13 `bc_jobs`

批量群发任务。

| 列 | 类型 | 说明 |
|----|------|------|
| id | uuid PK | |
| user_id | uuid FK | |
| msg_type | varchar(16) | `text` / `image` |
| content | text | 文字内容或图片说明 |
| image_url | varchar(1024) | 图片 URL |
| status | varchar(32) | `pending` / `running` / `completed` / `failed` |
| chat_ids | jsonb | 目标群 ID 列表 |
| results | jsonb | 每群执行结果 `[{chat_id, status, error?}]` |
| content_hash | varchar(64) | 审计用内容哈希 |
| created_at | timestamptz | |
| completed_at | timestamptz | |

---

## 5. 关键查询模式

### 统计汇总（实时或读快照）

```sql
SELECT product_name, spec, unit_price,
       SUM(quantity) AS total_qty,
       COUNT(DISTINCT buyer_nickname) AS buyer_count,
       SUM(amount_est) AS amount_est
FROM order_lines
WHERE chat_id = ANY(:chat_ids)
  AND message_at >= :from AND message_at < :to_end
  AND deleted_at IS NULL
GROUP BY product_name, spec, unit_price;
```

### 待复核队列

```sql
SELECT * FROM order_lines
WHERE needs_review = true AND deleted_at IS NULL
ORDER BY message_at DESC
LIMIT 50;
```

### 启用中的订阅（collector）

```sql
SELECT cs.*, c.name, c.external_key
FROM chat_subscriptions cs
JOIN chat_groups c ON c.id = cs.chat_id
WHERE cs.enabled = true;
```

---

## 6. 迁移版本

| Revision | 文件 | 内容 |
|----------|------|------|
| 001 | `001_initial_system_settings.py` | `system_settings` |
| 002 | `002_users.py` | `users` |
| 003 | `003_admin_accounts.py` | `admin_accounts` |
| 004 | `004_core_domain.py` | 业务核心 10 张表 |
| 005 | `005_table_module_prefixes.py` | 各模块表名加前缀 |
| 006 | `006_user_trial.py` | `trial_ends_at`、新用户 7 天试用 |

```bash
cd apps/server && .venv/bin/alembic upgrade head
```

---

## 7. 与小程序字段映射

| 小程序类型 | 数据库表 |
|------------|----------|
| `Subscription` | `chat_groups` + `chat_subscriptions` |
| `OrderLine` | `order_lines` |
| `StatsSummaryRow` | `stat_snapshots.summary_json` 或实时聚合 |
| `BroadcastRecord` | `bc_jobs` |
| `PendingUser` | `auth_users` (`status=pending`) |

---

## 8. 后续扩展（未入本期迁移）

新模块按前缀独立建表，例如：

| 前缀 | 表示例 | 用途 |
|------|--------|------|
| `llm_` | `llm_traces` | Ollama 调用审计 |
| `export_` | `export_files` | 导出文件元数据 |
| `pay_` | `pay_orders` | 支付（非一期） |

详见 [PROJECT_DESIGN.md](./PROJECT_DESIGN.md) §6、§8。
