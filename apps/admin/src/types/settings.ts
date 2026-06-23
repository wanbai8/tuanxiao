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
}

export interface DashboardOverview {
  pending_users: number
  active_users: number
  rejected_users: number
  pending_reviews: number
  broadcasts_today: number
  subscribed_chats: number
  api_status: string
}

export interface ReviewQueueItem {
  id: string
  chat_name: string
  message_text: string
  parsed_summary: string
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
  subscribed_at: string | null
}

export interface BroadcastAuditItem {
  id: string
  operator_name: string
  chat_count: number
  content_preview: string
  status: string
  created_at: string
}
