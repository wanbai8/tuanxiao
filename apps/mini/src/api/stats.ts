import { MOCK_SUBSCRIPTIONS } from './mock-data'
import {
  MOCK_ORDER_LINES,
  getStatsStale,
  setStatsStale,
} from './mock-orders'
import type { ExportPreview, OrderLine, OrderLineInput, OrderListResult } from '@/types/business'

export interface FetchOrdersParams {
  chat_ids: string[]
  from: string
  to: string
  product?: string
}

export async function fetchOrderLines(params: FetchOrdersParams): Promise<OrderListResult> {
  await delay(150)
  let items = MOCK_ORDER_LINES.filter((line) => {
    if (params.chat_ids.length && !params.chat_ids.includes(line.chat_id)) return false
    if (params.product && line.product_name !== params.product) return false
    const day = line.message_at.slice(0, 10)
    if (day < params.from || day > params.to) return false
    return true
  })
  if (!items.length && !params.product) {
    items = MOCK_ORDER_LINES.filter((line) => {
      if (params.chat_ids.length && !params.chat_ids.includes(line.chat_id)) return false
      return true
    })
  }
  items = items.sort((a, b) => b.message_at.localeCompare(a.message_at))
  const baseForProducts = MOCK_ORDER_LINES.filter((line) => {
    if (params.chat_ids.length && !params.chat_ids.includes(line.chat_id)) return false
    const day = line.message_at.slice(0, 10)
    if (day < params.from || day > params.to) return false
    return true
  })
  return {
    items,
    total: items.length,
    stats_stale: getStatsStale(),
    products: getProductOptions(baseForProducts.length ? baseForProducts : MOCK_ORDER_LINES).filter(
      (p) => p !== '全部商品',
    ),
  }
}

export async function deleteOrderLine(id: string): Promise<void> {
  await delay(120)
  const idx = MOCK_ORDER_LINES.findIndex((l) => l.id === id)
  if (idx >= 0) MOCK_ORDER_LINES.splice(idx, 1)
  setStatsStale(true)
}

export async function regenerateStats(_params: FetchOrdersParams): Promise<void> {
  await delay(300)
  setStatsStale(false)
}

export function getProductOptions(lines: OrderLine[]) {
  const set = new Set(lines.map((l) => l.product_name))
  return ['全部商品', ...Array.from(set)]
}

export const PRODUCT_OPTIONS = ['冬瓜回饼', '鸡蛋糕', '土鸡蛋', '红薯粉', '腊肉']

export async function getOrderLine(id: string): Promise<OrderLine | null> {
  await delay(50)
  return MOCK_ORDER_LINES.find((l) => l.id === id) || null
}

export async function saveOrderLine(
  input: OrderLineInput,
  id?: string,
): Promise<OrderLine> {
  await delay(200)
  const sub = MOCK_SUBSCRIPTIONS.find((s) => s.chat_id === input.chat_id)
  const chatName = sub?.name || '未知群聊'

  if (id) {
    const idx = MOCK_ORDER_LINES.findIndex((l) => l.id === id)
    if (idx >= 0) {
      MOCK_ORDER_LINES[idx] = {
        ...MOCK_ORDER_LINES[idx],
        chat_id: input.chat_id,
        chat_name: chatName,
        buyer_nickname: input.buyer_nickname,
        product_name: input.product_name,
        quantity: input.quantity,
        unit: input.unit,
        raw_text: input.remark || MOCK_ORDER_LINES[idx].raw_text,
        is_manual: true,
      }
      setStatsStale(true)
      return MOCK_ORDER_LINES[idx]
    }
  }

  const line: OrderLine = {
    id: `ol-${Date.now()}`,
    chat_id: input.chat_id,
    chat_name: chatName,
    buyer_nickname: input.buyer_nickname,
    product_name: input.product_name,
    quantity: input.quantity,
    unit: input.unit,
    raw_text: input.remark || '人工补录',
    confidence: 'high',
    message_at: new Date().toISOString(),
    is_manual: true,
  }
  MOCK_ORDER_LINES.unshift(line)
  setStatsStale(true)
  return line
}

export async function fetchExportPreview(params: FetchOrdersParams): Promise<ExportPreview> {
  await delay(100)
  const res = await fetchOrderLines({ ...params, product: undefined })
  return {
    group_count: params.chat_ids.length || 3,
    from: params.from,
    to: params.to,
    estimated_rows: res.total,
  }
}

export async function exportReport(_params: {
  format: 'xlsx' | 'csv'
  include_summary: boolean
  include_detail: boolean
}): Promise<string> {
  await delay(800)
  return 'https://example.com/export/tuanxiao-report.xlsx'
}

function delay(ms: number) {
  return new Promise((r) => setTimeout(r, ms))
}
