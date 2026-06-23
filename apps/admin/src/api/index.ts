import { api } from './http'
import type { DashboardOverview, UserPublic } from '@/types/settings'

export const usersApi = {
  list: (status?: string) => {
    const q = status ? `?status=${status}` : ''
    return api<{ items: UserPublic[]; total: number }>(`/api/v1/admin/users${q}`)
  },
  update: (id: string, body: { status?: string; role?: string }) =>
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
  queue: () => api<{ items: import('@/types/settings').ReviewQueueItem[]; total: number }>('/api/v1/admin/analyze/queue'),
  replay: (body: { chat_names: string[]; date_from: string; date_to: string }) =>
    api<{ task_id: string; message: string }>('/api/v1/admin/analyze/replay', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
}

export const broadcastsApi = {
  list: () =>
    api<{ items: import('@/types/settings').BroadcastAuditItem[]; total: number }>('/api/v1/admin/broadcasts'),
}
