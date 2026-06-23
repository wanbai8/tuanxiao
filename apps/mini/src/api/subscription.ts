import {
  MOCK_HOME_SUMMARY,
  MOCK_STATS_ROWS,
  MOCK_SUBSCRIPTIONS,
} from './mock-data'
import { MOCK_AVAILABLE_CHATS, syncSubscribedFlags } from './mock-chats'
import type { AvailableChat, HomeSummary, StatsSummary, Subscription } from '@/types/business'

export async function fetchSubscriptions(): Promise<Subscription[]> {
  await delay(120)
  return [...MOCK_SUBSCRIPTIONS]
}

export async function searchAvailableChats(q = ''): Promise<AvailableChat[]> {
  await delay(100)
  syncSubscribedFlags()
  const keyword = q.trim().toLowerCase()
  if (!keyword) return [...MOCK_AVAILABLE_CHATS]
  return MOCK_AVAILABLE_CHATS.filter(
    (c) => c.name.toLowerCase().includes(keyword) || c.last_message_preview.includes(keyword),
  )
}

export async function createSubscriptions(
  chatIds: string[],
  _backfillDays: number,
): Promise<void> {
  await delay(200)
  syncSubscribedFlags()
  for (const chatId of chatIds) {
    const chat = MOCK_AVAILABLE_CHATS.find((c) => c.chat_id === chatId)
    if (!chat || chat.subscribed) continue
    MOCK_SUBSCRIPTIONS.push({
      id: `sub-${Date.now()}-${chatId}`,
      chat_id: chat.chat_id,
      name: chat.name,
      status: 'active',
      last_message_at: new Date().toISOString(),
      last_message_preview: chat.last_message_preview,
    })
    chat.subscribed = true
  }
  MOCK_HOME_SUMMARY.subscription_count = MOCK_SUBSCRIPTIONS.length
}

export async function fetchHomeSummary(): Promise<HomeSummary> {
  await delay(80)
  return { ...MOCK_HOME_SUMMARY, subscription_count: MOCK_SUBSCRIPTIONS.length }
}

export async function fetchStatsSummary(_params: {
  chat_ids: string[]
  from: string
  to: string
}): Promise<StatsSummary> {
  await delay(200)
  const rows = MOCK_STATS_ROWS.filter((r) => {
    if (!_params.chat_ids.length) return true
    return _params.chat_ids.some((id) => {
      const sub = MOCK_SUBSCRIPTIONS.find((s) => s.chat_id === id)
      return sub && r.chat_name.includes(sub.name.slice(0, 4).replace(/[^\u4e00-\u9fa5]/g, ''))
    })
  })
  const list = rows.length ? rows : MOCK_STATS_ROWS
  const total_amount = list.reduce((s, r) => s + r.amount, 0)
  return { rows: list, total_amount }
}

export async function cancelSubscription(id: string): Promise<void> {
  await delay(100)
  const idx = MOCK_SUBSCRIPTIONS.findIndex((s) => s.id === id)
  if (idx >= 0) MOCK_SUBSCRIPTIONS.splice(idx, 1)
}

function delay(ms: number) {
  return new Promise((r) => setTimeout(r, ms))
}
