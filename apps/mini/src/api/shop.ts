import { request } from './http'

export const STOREFRONT_SID_KEY = 'storefront_sid'

export interface ShopVariant {
  id: string
  variant_name: string
  marker: string
  spec: string
  unit: string
  unit_price: number
  cover_image: string
}

export interface ShopListingItem {
  id: string
  catalog_id: string
  list_price: number
  max_total_qty: number | null
  sold_qty: number
  max_qty_per_user: number | null
  status: string
  pickup_note: string
  canonical_name: string
  spec: string
  unit: string
  cover_image: string
  short_desc: string
  min_qty: number
  step_qty: number
  variants: ShopVariant[]
}

export interface ShopStorefront {
  sid: string
  shop_name: string
  shop_avatar: string
  payment_enabled: boolean
  seller_user_id: string
  parent_user_id: string | null
  date: string
  listings: ShopListingItem[]
  can_resell: boolean
}

export interface DetailLayout {
  theme: string
  themes_available: string[]
  blocks: Array<Record<string, unknown>>
}

export interface ShopListingDetail {
  listing: ShopListingItem
  detail: string
  detail_layout: DetailLayout
  images: string[]
  can_resell: boolean
  parent_user_id: string | null
}

export interface ShopOrderItem {
  listing_id: string
  quantity: number
  variant_id?: string
}

export interface ShopOrderLine {
  id: string
  product_name: string
  quantity: number
  unit: string
  unit_price: number
  amount_est: number
  payment_status: string
  message_at: string
}

export interface ShopOrderResult {
  orders: ShopOrderLine[]
  payment_required: boolean
  prepay: Record<string, unknown> | null
}

export interface ShopShare {
  sid: string
  path: string
  payment_enabled: boolean
}

export function saveStorefrontSid(sid: string) {
  uni.setStorageSync(STOREFRONT_SID_KEY, sid)
}

export function getStorefrontSid(): string {
  return (uni.getStorageSync(STOREFRONT_SID_KEY) as string) || ''
}

export function fetchStorefront(sid: string, date?: string) {
  const q = date ? `&date=${encodeURIComponent(date)}` : ''
  return request<ShopStorefront>(`/api/v1/shop/storefront?sid=${encodeURIComponent(sid)}${q}`, {
    optionalAuth: true,
  })
}

export function fetchListingDetail(sid: string, listingId: string) {
  return request<ShopListingDetail>(
    `/api/v1/shop/listings/${listingId}?sid=${encodeURIComponent(sid)}`,
    { optionalAuth: true },
  )
}

export function createShopOrders(
  sid: string,
  body: {
    buyer_nickname: string
    buyer_phone: string
    remark: string
    items: ShopOrderItem[]
  },
) {
  return request<ShopOrderResult>(
    `/api/v1/shop/orders?sid=${encodeURIComponent(sid)}`,
    { method: 'POST', data: body },
  )
}

export function fetchShopOrders(sid: string, phone: string) {
  return request<ShopOrderLine[]>(
    `/api/v1/shop/orders?sid=${encodeURIComponent(sid)}&phone=${encodeURIComponent(phone)}`,
  )
}

export function fetchShareLink() {
  return request<ShopShare>('/api/v1/shop/share', { auth: true })
}

export function updateStorefrontSettings(body: { payment_enabled?: boolean; shop_name?: string }) {
  return request<{ payment_enabled: boolean; shop_name: string }>('/api/v1/shop/storefront/settings', {
    method: 'PUT',
    auth: true,
    data: body,
  })
}

export function forkResell(sid: string, listingId: string) {
  return request<{ link_id: string; child_catalog_id: string; child_product_name: string }>(
    '/api/v1/shop/resell/fork',
    { method: 'POST', auth: true, data: { sid, listing_id: listingId } },
  )
}

export function generateProductLayout(catalogId: string, announcement = '') {
  const q = announcement ? `?announcement=${encodeURIComponent(announcement)}` : ''
  return request<{ detail_layout: DetailLayout }>(
    `/api/v1/shop/catalog/${catalogId}/layout${q}`,
    { method: 'POST', auth: true },
  )
}

export function shopPrepay(sid: string, orderIds: string[], wxCode: string) {
  return request<Record<string, unknown>>('/api/v1/shop/pay/prepay', {
    method: 'POST',
    data: { sid, order_ids: orderIds, wx_code: wxCode },
  })
}

export const THEME_LABELS: Record<string, string> = {
  minimal: '简约',
  warm_grocery: '暖色市集',
  editorial: '杂志风',
}

export function cartKey(sid: string) {
  return `shop_cart_${sid}`
}

export interface CartLine {
  listing_id: string
  variant_id?: string
  quantity: number
  name: string
  unit: string
  unit_price: number
}

export function loadCart(sid: string): CartLine[] {
  try {
    return (uni.getStorageSync(cartKey(sid)) as CartLine[]) || []
  } catch {
    return []
  }
}

export function saveCart(sid: string, lines: CartLine[]) {
  uni.setStorageSync(cartKey(sid), lines)
}

export function clearCart(sid: string) {
  uni.removeStorageSync(cartKey(sid))
}
