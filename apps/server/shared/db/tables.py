"""数据库表名常量（按业务模块前缀划分，供 ORM ForeignKey 引用）。"""

# auth — 用户与鉴权
AUTH_USERS = "auth_users"
AUTH_ADMIN_ACCOUNTS = "auth_admin_accounts"

# sys — 系统配置
SYS_SETTINGS = "sys_settings"

# chat — 群聊与订阅
CHAT_GROUPS = "chat_groups"
CHAT_SUBSCRIPTIONS = "chat_subscriptions"

# msg — 消息采集
MSG_MESSAGES = "msg_messages"
MSG_SYNC_CURSORS = "msg_sync_cursors"

# camp — 团品活动
CAMP_CAMPAIGNS = "camp_campaigns"
CAMP_PRODUCTS = "camp_products"

# order — 接龙订单
ORDER_LINES = "order_lines"
ORDER_AUDITS = "order_audits"

# catalog — 团长产品库
CATALOG_PRODUCTS = "catalog_products"
CATALOG_ALIASES = "catalog_aliases"
CATALOG_LISTINGS = "catalog_listings"
CATALOG_VARIANTS = "catalog_product_variants"
CATALOG_SYNC_LOGS = "catalog_sync_logs"
PARSER_RULES = "parser_rules"

# stat — 统计快照
STAT_SNAPSHOTS = "stat_snapshots"

# bc — 批量群发
BC_JOBS = "bc_jobs"

# shop — C 端团购店铺
SHOP_STOREFRONTS = "shop_storefronts"
SHOP_RESELL_LINKS = "shop_resell_links"
