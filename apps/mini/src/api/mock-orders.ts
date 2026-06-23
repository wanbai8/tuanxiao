import type { OrderLine } from '@/types/business'

function todayAt(h: number, m: number) {
  const d = new Date()
  d.setHours(h, m, 0, 0)
  const pad = (n: number) => (n < 10 ? `0${n}` : `${n}`)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(h)}:${pad(m)}:00`
}

export const MOCK_ORDER_LINES: OrderLine[] = [
  {
    id: 'ol-1',
    chat_id: 'chat-ymy',
    chat_name: '👏云门苑土特产社区团购1️⃣群',
    buyer_nickname: '燕',
    product_name: '冬瓜回饼',
    quantity: 1,
    unit: '盒',
    raw_text: '@小丸子 我要一份冬瓜回饼',
    confidence: 'high',
    message_at: todayAt(11, 48),
    is_manual: false,
  },
  {
    id: 'ol-2',
    chat_id: 'chat-ymy',
    chat_name: '👏云门苑土特产社区团购1️⃣群',
    buyer_nickname: '小丸子',
    product_name: '冬瓜回饼',
    quantity: 2,
    unit: '盒',
    raw_text: '冬瓜回饼来2盒，谢谢团长',
    confidence: 'high',
    message_at: todayAt(11, 52),
    is_manual: false,
  },
  {
    id: 'ol-3',
    chat_id: 'chat-ymy',
    chat_name: '👏云门苑土特产社区团购1️⃣群',
    buyer_nickname: '阿芳',
    product_name: '鸡蛋糕',
    quantity: 1,
    unit: '盒',
    raw_text: '鸡蛋糕+1',
    confidence: 'medium',
    message_at: todayAt(12, 5),
    is_manual: false,
  },
  {
    id: 'ol-4',
    chat_id: 'chat-ymy',
    chat_name: '👏云门苑土特产社区团购1️⃣群',
    buyer_nickname: '李姐',
    product_name: '鸡蛋糕',
    quantity: 3,
    unit: '盒',
    raw_text: '我要三份鸡蛋糕，装一起',
    confidence: 'high',
    message_at: todayAt(12, 18),
    is_manual: false,
  },
  {
    id: 'ol-5',
    chat_id: 'chat-xmz',
    chat_name: '🔴小毛真选㊣欢乐团购2️⃣群',
    buyer_nickname: '王叔',
    product_name: '土鸡蛋',
    quantity: 2,
    unit: '箱',
    raw_text: '土鸡蛋2箱',
    confidence: 'high',
    message_at: todayAt(10, 30),
    is_manual: false,
  },
  {
    id: 'ol-6',
    chat_id: 'chat-xmz',
    chat_name: '🔴小毛真选㊣欢乐团购2️⃣群',
    buyer_nickname: '豆豆妈',
    product_name: '土鸡蛋',
    quantity: 1,
    unit: '箱',
    raw_text: '鸡蛋一箱，麻烦备注新鲜点的',
    confidence: 'medium',
    message_at: todayAt(10, 45),
    is_manual: false,
  },
  {
    id: 'ol-7',
    chat_id: 'chat-ymy',
    chat_name: '👏云门苑土特产社区团购1️⃣群',
    buyer_nickname: '未知',
    product_name: '冬瓜回饼',
    quantity: 1,
    unit: '盒',
    raw_text: '我也要',
    confidence: 'review',
    message_at: todayAt(13, 2),
    is_manual: false,
  },
  {
    id: 'ol-8',
    chat_id: 'chat-ymy',
    chat_name: '👏云门苑土特产社区团购1️⃣群',
    buyer_nickname: '张团长邻居',
    product_name: '冬瓜回饼',
    quantity: 1,
    unit: '盒',
    raw_text: '补录：电话订购1盒',
    confidence: 'high',
    message_at: todayAt(14, 20),
    is_manual: true,
  },
]

let statsStale = false

export function getStatsStale() {
  return statsStale
}

export function setStatsStale(value: boolean) {
  statsStale = value
}
