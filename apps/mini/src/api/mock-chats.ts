import { MOCK_SUBSCRIPTIONS } from './mock-data'
import type { AvailableChat } from '@/types/business'

export const MOCK_AVAILABLE_CHATS: AvailableChat[] = [
  {
    chat_id: 'chat-ymy',
    name: '👏云门苑土特产社区团购1️⃣群',
    last_message_preview: '今日团品：冬瓜回饼、鸡蛋糕',
    subscribed: true,
  },
  {
    chat_id: 'chat-xmz',
    name: '🔴小毛真选㊣欢乐团购2️⃣群',
    last_message_preview: '团长：明天到货通知',
    subscribed: true,
  },
  {
    chat_id: 'chat-zc',
    name: '装车群·云门苑专线',
    last_message_preview: '本周装车时间表已更新',
    subscribed: true,
  },
  {
    chat_id: 'chat-new1',
    name: '👏云门苑土特产社区团购2️⃣群',
    last_message_preview: '接龙：土鸡蛋、红薯粉',
    subscribed: false,
  },
  {
    chat_id: 'chat-new2',
    name: '邻里优选团购群',
    last_message_preview: '今日暂停接龙',
    subscribed: false,
  },
  {
    chat_id: 'chat-new3',
    name: '🔴小毛真选㊣欢乐团购3️⃣群',
    last_message_preview: '新团品预告：腊肉',
    subscribed: false,
  },
]

export function syncSubscribedFlags() {
  const ids = new Set(MOCK_SUBSCRIPTIONS.map((s) => s.chat_id))
  MOCK_AVAILABLE_CHATS.forEach((c) => {
    c.subscribed = ids.has(c.chat_id)
  })
}
