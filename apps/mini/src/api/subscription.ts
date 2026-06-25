import { request } from './http'
import type {
  AvailableChat,
  HomeSummary,
  StatsSummary,
  Subscription,
} from '@/types/business'

function qs(params: Record<string, string | number | undefined>) {
  const parts = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
  return parts.length ? `?${parts.join('&')}` : ''
}

export async function fetchSubscriptions(sync = false): Promise<Subscription[]> {
  const res = await request<{ items: Subscription[] }>(
    `/api/v1/subscriptions${qs({ sync: sync ? '1' : undefined })}`,
    { auth: true, timeout: sync ? 90_000 : undefined },
  )
  return res.items
}

export async function searchAvailableChats(q = ''): Promise<AvailableChat[]> {
  const res = await request<{ items: AvailableChat[] }>(
    `/api/v1/chats/available${qs({ q })}`,
    { auth: true, timeout: 90_000 },
  )
  return res.items
}

export async function createSubscriptions(
  chatIds: string[],
  backfillDays: number,
): Promise<void> {
  await request('/api/v1/subscriptions', {
    method: 'POST',
    auth: true,
    data: { chat_ids: chatIds, backfill_days: backfillDays },
  })
}

export async function fetchHomeSummary(sync = false): Promise<HomeSummary> {
  return request<HomeSummary>(`/api/v1/home/summary${qs({ sync: sync ? '1' : undefined })}`, {
    auth: true,
    timeout: sync ? 180_000 : 60_000,
  })
}

export async function fetchStatsSummary(params: {
  chat_ids: string[]
  from: string
  to: string
  /** false 只读库内已有统计，不拉微信 */
  sync?: boolean
  /** 仅统计 last_published_at 为当日的开团产品 */
  only_published_today?: boolean
}): Promise<StatsSummary> {
  const doSync = params.sync !== false
  return request<StatsSummary>(
    `/api/v1/stats/summary${qs({
      chat_ids: params.chat_ids.join(','),
      from: params.from,
      to: params.to,
      sync: doSync ? '1' : '0',
      only_published_today: params.only_published_today ? '1' : undefined,
    })}`,
    { auth: true, timeout: doSync ? 180_000 : 60_000 },
  )
}

export async function cancelSubscription(id: string): Promise<void> {
  await request(`/api/v1/subscriptions/${id}`, { method: 'DELETE', auth: true })
}

export async function updateChatShortName(
  chatId: string,
  shortName: string,
): Promise<Subscription> {
  return request<Subscription>(`/api/v1/subscriptions/${chatId}/short-name`, {
    method: 'PATCH',
    auth: true,
    data: { short_name: shortName },
  })
}

export async function updateSubscriptionCatalogAutoSync(
  chatId: string,
  enabled: boolean | null,
): Promise<Subscription> {
  return request<Subscription>(`/api/v1/subscriptions/${chatId}/catalog-auto-sync`, {
    method: 'PATCH',
    auth: true,
    data: { enabled },
  })
}
