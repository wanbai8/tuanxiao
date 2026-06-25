import { api } from './http'
import type { DashboardOverview, UserPublic } from '@/types/settings'

export const usersApi = {
  list: (status?: string) => {
    const q = status ? `?status=${status}` : ''
    return api<{ items: UserPublic[]; total: number }>(`/api/v1/admin/users${q}`)
  },
  update: (id: string, body: { status?: string; role?: string; extend_trial_days?: number }) =>
    api<UserPublic>(`/api/v1/admin/users/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
}

export const dashboardApi = {
  overview: () => api<DashboardOverview>('/api/v1/admin/dashboard/overview'),
}

export const chatsApi = {
  list: () => api<{ items: import('@/types/settings').ChatAdminItem[]; total: number }>('/api/v1/admin/chats'),
  subscriptions: () =>
    api<{ items: import('@/types/settings').SubscriptionRow[]; total: number }>('/api/v1/admin/subscriptions'),
}

export const analyzeApi = {
  queue: (tab = 'all') =>
    api<{ items: import('@/types/settings').ReviewQueueItem[]; total: number }>(
      `/api/v1/admin/analyze/queue?tab=${tab}`,
    ),
  approve: (body: {
    order_line_id: string
    corrected_product?: string
    corrected_quantity?: number
    corrected_unit?: string
    catalog_id?: string
    remember_alias?: boolean
    alias?: string
  }) =>
    api<void>('/api/v1/admin/analyze/approve', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  reject: (body: { order_line_id: string; reason?: string }) =>
    api<void>('/api/v1/admin/analyze/reject', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  requeueLlm: (body: { order_line_id: string }) =>
    api<{ message_id: string; order_lines: number; status: string }>(
      '/api/v1/admin/analyze/requeue-llm',
      { method: 'POST', body: JSON.stringify(body) },
    ),
  replay: (body: { chat_names: string[]; date_from: string; date_to: string }) =>
    api<{ task_id: string; message: string }>('/api/v1/admin/analyze/replay', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
}

export const catalogApi = {
  list: (userId: string) =>
    api<import('@/types/settings').CatalogProduct[]>(`/api/v1/admin/catalog/products?user_id=${userId}`),
  create: (body: {
    user_id: string
    canonical_name: string
    spec?: string
    unit?: string
    unit_price?: number
    enabled?: boolean
    sort_order?: number
  }) =>
    api<import('@/types/settings').CatalogProduct>('/api/v1/admin/catalog/products', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  remove: (id: string) =>
    api<void>(`/api/v1/admin/catalog/products/${id}`, { method: 'DELETE' }),
}

export const broadcastsApi = {
  list: () =>
    api<{ items: import('@/types/settings').BroadcastAuditItem[]; total: number }>('/api/v1/admin/broadcasts'),
}

export const statsApi = {
  orders: (params: { from: string; to: string; chat_id?: string; product?: string; limit?: number }) => {
    const q = new URLSearchParams({ from: params.from, to: params.to })
    if (params.chat_id) q.set('chat_id', params.chat_id)
    if (params.product) q.set('product', params.product)
    if (params.limit) q.set('limit', String(params.limit))
    return api<{
      items: import('@/types/settings').AdminOrderLine[]
      total: number
      products: string[]
    }>(`/api/v1/admin/stats/orders?${q}`)
  },
}

export const systemApi = {
  status: () =>
    api<{ items: { name: string; status: string; detail: string }[] }>('/api/v1/admin/system/status'),
}

export { agentChatApi } from './agent-chat'
export type { AgentChatMessage, AgentChatSession } from './agent-chat'
