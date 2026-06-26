export interface Subscription {
  id: string
  chat_id: string
  name: string
  short_name?: string
  display_name?: string
  status: 'active' | 'collecting'
  last_message_at: string
  last_message_preview: string
  catalog_auto_sync?: boolean | null
}

export interface StatsSummaryRow {
  chat_name: string
  product: string
  cover_image?: string
  spec: string
  unit: string
  unit_price: number
  quantity: number
  buyer_count: number
  amount: number
}

export interface StatsSyncMeta {
  ran_collect: boolean
  skipped_recent: boolean
  ran_analyze: boolean
  messages_inserted: number
  messages_fetched: number
  parsed: number
  order_lines: number
  pending_remaining: number
  errors: string[]
}

export interface StatsSummary {
  rows: StatsSummaryRow[]
  total_amount: number
  pending_review_count?: number
  /** 群内仍有待机器解析的消息数 */
  parse_pending_count?: number
  /** 当前查询日期范围内待解析消息数（重置进度用） */
  parse_pending_in_range?: number
  sync?: StatsSyncMeta | null
}

export interface HomeSummary {
  today_orders: number
  today_income: number
  pending_review: number
  product_rows: StatsSummaryRow[]
}

export interface BroadcastRecord {
  id: string
  sent_at: string
  group_count: number
  status: 'success' | 'partial' | 'failed'
  type?: 'text' | 'image'
  preview?: string
}

export interface AvailableChat {
  chat_id: string
  name: string
  short_name?: string
  display_name?: string
  last_message_preview: string
  subscribed: boolean
}

export interface BroadcastJobItem {
  chat_id: string
  chat_name: string
  status: 'pending' | 'sending' | 'success' | 'failed'
  error?: string
}

export interface BroadcastJob {
  id: string
  type: 'text' | 'image'
  content: string
  status: 'running' | 'completed' | 'failed'
  progress: number
  total: number
  items: BroadcastJobItem[]
  created_at: string
}

export interface PendingUser {
  id: string
  nickname: string
  avatar_url: string
  phone: string
  status: 'pending' | 'active' | 'rejected'
  applied_at: string
}

export interface ExportPreview {
  group_count: number
  from: string
  to: string
  estimated_rows: number
}

export interface OrderLineInput {
  chat_id: string
  buyer_nickname: string
  product_name: string
  quantity: number
  unit: string
  remark?: string
}

export type DatePreset = 'today' | 'yesterday' | 'week' | 'custom'

export type OrderConfidence = 'high' | 'medium' | 'low' | 'review'

export interface OrderLine {
  id: string
  chat_id: string
  chat_name: string
  buyer_nickname: string
  buyer_avatar_url?: string
  product_name: string
  spec?: string
  quantity: number
  unit: string
  raw_text: string
  confidence: OrderConfidence
  /** 0~1，API 统一推算 */
  confidence_score?: number
  parse_source?: string
  review_status?: string
  match_note?: string | null
  message_at: string
  is_manual: boolean
  order_source?: string
  buyer_phone?: string
  payment_status?: string
  seller_user_id?: string
}

export interface OrderListResult {
  items: OrderLine[]
  total: number
  stats_stale: boolean
  products: string[]
}

export type CatalogProductStatus = 'draft' | 'active' | 'off_shelf' | 'archived'
export type CatalogListingStatus = 'draft' | 'active' | 'sold_out' | 'closed'

export interface CatalogProduct {
  id: string
  user_id: string
  canonical_name: string
  sku_code: string
  spec: string
  category: string
  unit: string
  unit_price: number
  cost_price: number
  cover_image: string
  images: string[]
  short_desc: string
  detail: string
  tags: string[]
  is_weighted: boolean
  min_qty: number
  step_qty: number
  max_qty_per_user: number | null
  status: CatalogProductStatus
  remark: string
  enabled: boolean
  sort_order: number
  last_published_at: string | null
  publish_count: number
  created_at?: string
  updated_at?: string
}

export interface CatalogListing {
  id: string
  catalog_id: string
  chat_id: string | null
  publish_seq: number
  list_price: number
  max_total_qty: number | null
  sold_qty: number
  max_qty_per_user: number | null
  status: CatalogListingStatus
  published_at: string | null
  ended_at: string | null
  pickup_note: string
  announcement: string
  created_at?: string
}

export interface CatalogSyncSummary {
  created: number
  updated: number
  unchanged: number
  listings: number
  skipped: number
}

export interface CatalogSyncSettings {
  enabled: boolean
  enabled_at?: string | null
  last_run_at?: string | null
  last_summary?: CatalogSyncSummary | null
}

export interface CatalogSyncRunResult {
  scanned: number
  matched: number
  products_created: number
  products_updated: number
  products_unchanged: number
  listings_created: number
  aliases_added: number
  skipped: number
  errors: string[]
}

export interface CatalogSyncLog {
  id: string
  action: string
  created_at: string
  catalog_id?: string | null
  catalog_name: string
  chat_id?: string | null
  message_id?: string | null
  listing_id?: string | null
  changed_fields: string[]
  error: string
}

export interface CatalogAlias {
  id: string
  alias: string
  source?: string
}

export interface CatalogVariant {
  id?: string | null
  marker: string
  variant_name: string
  spec: string
  unit: string
  unit_price: number
  cover_image: string
  sort_order: number
  enabled?: boolean
}

export interface CatalogAnnouncementSummary {
  message_id: string
  chat_id: string
  chat_name: string
  title: string
  preview: string
  sent_at: string | null
}

export interface CatalogAnnouncementPreview {
  found: boolean
  message_id?: string | null
  chat_id?: string | null
  chat_name?: string
  sent_at?: string | null
  title?: string
  canonical_name?: string
  short_desc?: string
  detail?: string
  spec?: string
  unit?: string
  unit_price?: number
  tags?: string[]
  announcement?: string
  cover_image?: string
  images?: string[]
  variants?: CatalogVariant[]
}
