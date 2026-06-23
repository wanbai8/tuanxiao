export interface Subscription {
  id: string
  chat_id: string
  name: string
  status: 'active' | 'collecting'
  last_message_at: string
  last_message_preview: string
}

export interface StatsSummaryRow {
  chat_name: string
  product: string
  spec: string
  unit_price: number
  quantity: number
  buyer_count: number
  amount: number
}

export interface StatsSummary {
  rows: StatsSummaryRow[]
  total_amount: number
}

export interface HomeSummary {
  today_orders: number
  subscription_count: number
  pending_review: number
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
  product_name: string
  quantity: number
  unit: string
  raw_text: string
  confidence: OrderConfidence
  message_at: string
  is_manual: boolean
}

export interface OrderListResult {
  items: OrderLine[]
  total: number
  stats_stale: boolean
  products: string[]
}
