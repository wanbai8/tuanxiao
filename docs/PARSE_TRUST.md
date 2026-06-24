# 解析可信闭环

## order_lines 新增字段（007+）

| 字段 | 说明 |
|------|------|
| `parse_source` | `rule` / `llm` / `manual` |
| `review_status` | `auto_ok` / `pending` / `approved` / `rejected` |
| `match_note` | 匹配说明，如 `alias:冬饼` |
| `catalog_id` | 产品库 FK（008+） |

统计与导出仅包含 `review_status IN (auto_ok, approved)`。

## 产品库（008+）

- `catalog_products`：团长标准 SKU
- `catalog_aliases`：群聊写法别名
- `parser_rules`：验收沉淀规则（009+）

导入初始库：`python scripts/import-catalog-from-orders.py --user-id <团长UUID>`
