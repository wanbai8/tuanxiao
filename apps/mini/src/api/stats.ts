import { request } from './http'
import type { ExportPreview, OrderLine, OrderLineInput, OrderListResult } from '@/types/business'

export interface FetchOrdersParams {
  chat_ids: string[]
  from: string
  to: string
  product?: string
  sync?: boolean
  order_source?: 'wechat_group' | 'mini_shop' | ''
  include_children?: boolean
}

function qs(params: Record<string, string | number | boolean | undefined>) {
  const parts = Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
  return parts.length ? `?${parts.join('&')}` : ''
}

export async function fetchOrderLines(params: FetchOrdersParams): Promise<OrderListResult> {
  const doSync = params.sync !== false
  return request<OrderListResult>(
    `/api/v1/stats/orders${qs({
      chat_ids: params.chat_ids.join(','),
      from: params.from,
      to: params.to,
      product: params.product,
      order_source: params.order_source,
      include_children: params.include_children ? '1' : undefined,
      sync: doSync ? '1' : '0',
    })}`,
    { auth: true, timeout: doSync ? 180_000 : 60_000 },
  )
}

export async function fetchPendingOrderLines(params: FetchOrdersParams): Promise<OrderListResult> {
  const doSync = params.sync !== false
  return request<OrderListResult>(
    `/api/v1/stats/pending${qs({
      chat_ids: params.chat_ids.join(','),
      from: params.from,
      to: params.to,
      sync: doSync ? '1' : '0',
    })}`,
    { auth: true, timeout: doSync ? 180_000 : 60_000 },
  )
}

export async function deleteOrderLine(id: string): Promise<void> {
  await request(`/api/v1/order-lines/${id}`, { method: 'DELETE', auth: true })
}

export async function approveOrderLine(id: string): Promise<OrderLine> {
  return request<OrderLine>(`/api/v1/order-lines/${id}/approve`, {
    method: 'POST',
    auth: true,
  })
}

export async function regenerateStats(params: FetchOrdersParams): Promise<void> {
  await request(
    `/api/v1/stats/regenerate${qs({
      chat_ids: params.chat_ids.join(','),
      from: params.from,
      to: params.to,
    })}`,
    { method: 'POST', auth: true },
  )
}

export interface StatsReparseResult {
  messages_queued: number
  parsed: number
  skipped: number
  failed: number
  order_lines: number
  deleted_lines: number
  background?: boolean
}

export async function reparseStats(params: FetchOrdersParams): Promise<StatsReparseResult> {
  return request<StatsReparseResult>(
    `/api/v1/stats/reparse${qs({
      chat_ids: params.chat_ids.join(','),
      from: params.from,
      to: params.to,
    })}`,
    { method: 'POST', auth: true, timeout: 60_000 },
  )
}

export const PRODUCT_OPTIONS: string[] = []

export interface OrderLineBundle {
  items: OrderLine[]
  raw_text: string
}

export async function getOrderLine(id: string): Promise<OrderLineBundle | null> {
  try {
    return await request<OrderLineBundle>(`/api/v1/order-lines/${id}`, { auth: true })
  } catch {
    return null
  }
}

export async function patchOrderLine(
  id: string,
  data: { quantity?: number; unit?: string },
): Promise<OrderLine> {
  return request<OrderLine>(`/api/v1/order-lines/${id}`, {
    method: 'PATCH',
    auth: true,
    data,
  })
}

export async function saveOrderLine(
  input: OrderLineInput,
  id?: string,
): Promise<OrderLine> {
  if (id) {
    return request<OrderLine>(`/api/v1/order-lines/${id}`, {
      method: 'PATCH',
      auth: true,
      data: {
        chat_id: input.chat_id,
        buyer_nickname: input.buyer_nickname,
        product_name: input.product_name,
        quantity: input.quantity,
        unit: input.unit,
        remark: input.remark,
      },
    })
  }
  return request<OrderLine>('/api/v1/order-lines', {
    method: 'POST',
    auth: true,
    data: {
      chat_id: input.chat_id,
      buyer_nickname: input.buyer_nickname,
      product_name: input.product_name,
      quantity: input.quantity,
      unit: input.unit,
      remark: input.remark,
    },
  })
}

export async function fetchExportPreview(params: FetchOrdersParams): Promise<ExportPreview> {
  const res = await request<{ group_count: number; from: string; to: string; estimated_rows: number }>(
    `/api/v1/stats/export/preview${qs({
      chat_ids: params.chat_ids.join(','),
      from: params.from,
      to: params.to,
    })}`,
    { auth: true },
  )
  return {
    group_count: res.group_count,
    from: res.from,
    to: res.to,
    estimated_rows: res.estimated_rows,
  }
}

export async function exportReport(params: {
  format: 'xlsx' | 'csv'
  include_summary: boolean
  include_detail: boolean
  chat_ids: string[]
  from: string
  to: string
}): Promise<string> {
  const res = await request<{ download_url: string }>(
    `/api/v1/stats/export${qs({
      format: params.format,
      chat_ids: params.chat_ids.join(','),
      from: params.from,
      to: params.to,
      include_summary: params.include_summary,
      include_detail: params.include_detail,
    })}`,
    { method: 'POST', auth: true },
  )
  return res.download_url
}
