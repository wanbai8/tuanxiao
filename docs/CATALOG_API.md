# 产品库 API 字段说明（v010）

> 迁移：`010_catalog_enrich`  
> 前缀：`catalog_`  
> 管理端基路径：`/api/v1/admin/catalog`

## 设计原则

| 表 | 职责 |
|----|------|
| `catalog_products` | **产品主数据**（SPU）：图片、介绍、默认价、规格、关键字 |
| `catalog_listings` | **单次发布**（Listing）：发布时间、本轮超单、发布次数序号、截单 |
| `catalog_aliases` | **群聊别名** → 标准 SKU（解析匹配用，已有） |

订单行 `order_lines.catalog_listing_id` 可关联到具体一轮发布（后续解析管线接入）。

---

## 1. 产品主数据 `catalog_products`

### 字段表

| 字段 | API 名 | 类型 | 必填 | 说明 |
|------|--------|------|------|------|
| id | `id` | uuid | 自动 | 主键 |
| user_id | `user_id` | uuid | 是 | 所属团长 |
| 标准品名 | `canonical_name` | string(256) | 是 | 统计与匹配主名 |
| SKU 编码 | `sku_code` | string(64) | 否 | 内部编码、导出对账 |
| 规格 | `spec` | string(128) | 否 | 如「大份」「500g」 |
| 分类 | `category` | string(128) | 否 | 类目（暂字符串，可升分类表） |
| 默认单位 | `unit` | string(32) | 是 | 份/斤/个/件，与接龙语法一致 |
| 默认单价 | `unit_price` | decimal | 是 | 产品库默认售价 |
| 成本价 | `cost_price` | decimal | 否 | 毛利核算（可选） |
| 封面图 | `cover_image` | url | 否 | 单张封面 URL |
| 图片列表 | `images` | string[] | 否 | 多图 URL |
| 一句话介绍 | `short_desc` | string(512) | 否 | 列表展示 |
| 详情介绍 | `detail` | text | 否 | 富文本/Markdown |
| 关键字标签 | `tags` | string[] | 否 | 搜索；**解析别名请用 aliases 表** |
| 是否称重 | `is_weighted` | bool | 否 | 斤/两计价 |
| 起订量 | `min_qty` | int | 否 | 默认 1 |
| 购买步进 | `step_qty` | int | 否 | 须按 N 的倍数买 |
| 单人限购 | `max_qty_per_user` | int? | 否 | null=不限 |
| 主数据状态 | `status` | enum | 是 | 见下表 |
| 内部备注 | `remark` | text | 否 | 不对团员展示 |
| 启用开关 | `enabled` | bool | 是 | 快速上下架 |
| 排序 | `sort_order` | int | 否 | 列表排序 |
| 最近发布时间 | `last_published_at` | datetime? | 自动 | 冗余，发布时更新 |
| 累计发布次数 | `publish_count` | int | 自动 | 冗余，每次 active 发布 +1 |
| 创建/更新 | `created_at` / `updated_at` | datetime | 自动 | |

### `status` 枚举（主数据）

| 值 | 含义 |
|----|------|
| `draft` | 草稿，未对外 |
| `active` | 正常可发布 |
| `off_shelf` | 下架，不再新开团 |
| `archived` | 归档历史品 |

---

## 2. 发布记录 `catalog_listings`

### 字段表

| 字段 | API 名 | 类型 | 必填 | 说明 |
|------|--------|------|------|------|
| id | `id` | uuid | 自动 | 主键 |
| user_id | `user_id` | uuid | 是 | 团长 |
| catalog_id | `catalog_id` | uuid | 是 | 关联产品主数据 |
| chat_id | `chat_id` | uuid? | 否 | 发布到哪个群（可空=全订阅群） |
| 发布序号 | `publish_seq` | int | 自动 | 该 SKU 第几次发布 |
| 本轮单价 | `list_price` | decimal | 否 | 默认继承 `unit_price` |
| 总量上限 | `max_total_qty` | int? | 否 | **超单数量**（本轮总限购） |
| 已售数量 | `sold_qty` | int | 自动 | 冗余，后续由订单汇总 |
| 单人限购 | `max_qty_per_user` | int? | 否 | 本轮每人上限 |
| 发布状态 | `status` | enum | 是 | 见下表 |
| 发布时间 | `published_at` | datetime? | 否 | 开团时刻；`active` 时可自动填 now |
| 截单时间 | `ended_at` | datetime? | 否 | 结束接单 |
| 取货说明 | `pickup_note` | text | 否 | 到店/配送说明 |
| 来源公告 | `source_message_id` | uuid? | 否 | 关联 `msg_messages`（自动识别开团用） |
| 公告原文 | `announcement` | text | 否 | 团长开团文案快照 |
| 创建/更新 | `created_at` / `updated_at` | datetime | 自动 | |

### `status` 枚举（发布）

| 值 | 含义 |
|----|------|
| `draft` | 草稿 |
| `active` | 开团中 |
| `sold_out` | 本轮售罄 |
| `closed` | 已截单结束 |

---

## 3. HTTP API

### 产品

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/catalog/products?user_id=` | 列表 |
| POST | `/catalog/products` | 创建（body: `CatalogProductCreate`） |
| PUT | `/catalog/products/{id}` | 更新（body: `CatalogProductUpdate`） |
| DELETE | `/catalog/products/{id}` | 删除 |
| POST | `/catalog/products/{id}/aliases?user_id=` | 添加别名 |

### 发布

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/catalog/listings?user_id=&catalog_id=&status=` | 发布列表 |
| GET | `/catalog/listings/{id}` | 单条 |
| POST | `/catalog/listings` | 创建发布 |
| PUT | `/catalog/listings/{id}` | 更新/截单/改价 |

### 创建发布示例

```json
POST /api/v1/admin/catalog/listings
{
  "user_id": "8932acca-33ea-4dfd-9982-924781e090e0",
  "catalog_id": "34084282-2bab-49e3-8299-a4724272da57",
  "chat_id": "606e3532-1da9-400b-a47f-3db7d9ae806e",
  "list_price": 15.0,
  "max_total_qty": 100,
  "max_qty_per_user": 5,
  "status": "active",
  "announcement": "今日生蚝到货，15元/件",
  "pickup_note": "明天下午到店取"
}
```

响应中 `publish_seq` 自动递增，`published_at` 在 `status=active` 时自动写入。

---

## 4. 与订单、解析的关系（后续接入）

| 关联 | 说明 |
|------|------|
| `order_lines.catalog_id` | 已有，绑定标准 SKU |
| `order_lines.catalog_listing_id` | **新增**，绑定本轮发布 |
| `catalog_aliases` + `parser_rules` | 群聊品名 → SKU |
| `camp_campaigns` | 旧活动表保留；新功能优先 `catalog_listings` |

**尚未实现（下一阶段）：**

- 公告消息自动创建 `catalog_listing`
- 解析时自动挂 `catalog_listing_id`
- `sold_qty` 随订单实时汇总

---

## 5. 迁移执行

```bash
cd apps/server && .venv/bin/alembic upgrade head
```
