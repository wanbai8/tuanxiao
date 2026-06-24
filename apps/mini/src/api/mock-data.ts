import type {
  BroadcastRecord,
  HomeSummary,
  StatsSummary,
  Subscription,
} from '@/types/business'

export const MOCK_SUBSCRIPTIONS: Subscription[] = [
  {
    id: 'sub-1',
    chat_id: 'chat-ymy',
    name: '👏云门苑土特产社区团购1️⃣群',
    status: 'active',
    last_message_at: '2026-06-23T11:12:00',
    last_message_preview: '今日团品：冬瓜回饼、鸡蛋糕，接龙截止今晚8点',
  },
  {
    id: 'sub-2',
    chat_id: 'chat-xmz',
    name: '🔴小毛真选㊣欢乐团购2️⃣群',
    status: 'collecting',
    last_message_at: '2026-06-22T18:40:00',
    last_message_preview: '团长：明天到货通知，请核对订单',
  },
  {
    id: 'sub-3',
    chat_id: 'chat-zc',
    name: '装车群·云门苑专线',
    status: 'active',
    last_message_at: '2026-06-21T09:15:00',
    last_message_preview: '本周装车时间表已更新',
  },
]

export const MOCK_HOME_SUMMARY: HomeSummary = {
  today_orders: 47,
  subscription_count: MOCK_SUBSCRIPTIONS.length,
  pending_review: 3,
}

export const MOCK_STATS_ROWS: StatsSummary['rows'] = [
  {
    chat_name: '云门苑土特产群',
    product: '冬瓜回饼',
    spec: '500g/袋',
    unit: '袋',
    unit_price: 22,
    quantity: 28,
    buyer_count: 24,
    amount: 616,
  },
  {
    chat_name: '云门苑土特产群',
    product: '鸡蛋糕',
    spec: '6枚/盒',
    unit: '盒',
    unit_price: 18.5,
    quantity: 35,
    buyer_count: 31,
    amount: 647.5,
  },
  {
    chat_name: '小毛真选群',
    product: '土鸡蛋',
    spec: '30枚/箱',
    unit: '箱',
    unit_price: 45,
    quantity: 12,
    buyer_count: 11,
    amount: 540,
  },
]

export const MOCK_BROADCASTS: BroadcastRecord[] = [
  {
    id: 'bc-1',
    sent_at: '2026-06-23T14:00:00',
    group_count: 3,
    status: 'success',
    type: 'text',
    preview: '各位团长下午到货，请核对订单',
  },
  {
    id: 'bc-2',
    sent_at: '2026-06-22T10:30:00',
    group_count: 2,
    status: 'success',
    type: 'text',
    preview: '今日团品截止提醒',
  },
  {
    id: 'bc-3',
    sent_at: '2026-06-20T16:45:00',
    group_count: 5,
    status: 'partial',
    type: 'image',
    preview: '[图片消息]',
  },
]
