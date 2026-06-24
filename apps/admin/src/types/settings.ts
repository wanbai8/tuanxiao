export interface SettingFieldSchema {
  key: string
  label: string
  description: string
  field_type: string
  is_secret: boolean
  default: string
}

export interface SettingGroupSchema {
  group: string
  label: string
  description: string
  fields: SettingFieldSchema[]
}

export interface SettingValueItem {
  key: string
  label: string
  value: string
  display_value: string
  is_secret: boolean
  field_type: string
  description: string
  is_set: boolean
}

export interface SettingGroupValues {
  group: string
  label: string
  description: string
  items: SettingValueItem[]
}

export interface SettingsSchemaResponse {
  groups: SettingGroupSchema[]
}

export interface SettingGroupUpdate {
  values: Record<string, string | null>
}

export interface UserPublic {
  id: string
  nickname: string
  avatar_url: string
  phone: string
  role: string
  status: string
  trial_ends_at?: string | null
  trial_active?: boolean
  trial_days_remaining?: number | null
}

export interface DashboardOverview {
  pending_users: number
  active_users: number
  rejected_users: number
  pending_reviews: number
  broadcasts_today: number
  subscribed_chats: number
  api_status: string
  order_lines_total: number
  rule_auto_ok: number
  llm_pending: number
  unknown_product_pending: number
  rule_auto_ok_pct: number
  llm_pending_pct: number
  catalog_products: number
}

export interface CatalogProduct {
  id: string
  canonical_name: string
  spec: string
  unit: string
  unit_price: number
  enabled: boolean
  sort_order: number
}

export interface ReviewQueueItem {
  id: string
  order_line_id: string
  chat_name: string
  buyer_nickname: string
  buyer_avatar_url: string
  owner_user_id: string | null
  message_text: string
  parsed_summary: string
  product_name: string
  quantity: number
  unit: string
  parse_source: string
  review_status: string
  match_note: string
  catalog_id: string | null
  suggested_catalog_id: string | null
  auto_matched: boolean
  confidence: number
  created_at: string
}

export interface ChatAdminItem {
  id: string
  name: string
  subscriber_count: number
  message_count: number
  last_active_at: string | null
}

export interface SubscriptionRow {
  user_id: string
  nickname: string
  chat_id: string
  chat_name: string
  enabled: boolean
  subscribed_at: string
}

export interface AdminOrderLine {
  id: string
  chat_id: string
  chat_name: string
  buyer_nickname: string
  buyer_avatar_url: string
  product_name: string
  quantity: number
  unit: string
  raw_text: string
  confidence: string
  confidence_score?: number
  message_at: string
}

export interface BroadcastAuditItem {
  id: string
  operator_name: string
  chat_count: number
  content_preview: string
  status: string
  created_at: string
}
