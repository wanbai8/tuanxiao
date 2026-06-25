import { request } from './http'
import type {
  CatalogAlias,
  CatalogAnnouncementPreview,
  CatalogAnnouncementSummary,
  CatalogListing,
  CatalogProduct,
  CatalogSyncLog,
  CatalogSyncRunResult,
  CatalogSyncSettings,
  CatalogVariant,
} from '@/types/business'

export function fetchCatalogProducts() {
  return request<CatalogProduct[]>('/api/v1/catalog/products', { auth: true })
}

export function fetchCatalogProduct(id: string) {
  return request<CatalogProduct>(`/api/v1/catalog/products/${id}`, { auth: true })
}

export function fetchCatalogProductVariants(productId: string) {
  return request<CatalogVariant[]>(`/api/v1/catalog/products/${productId}/variants`, { auth: true })
}

export function updateCatalogProductVariants(
  productId: string,
  variants: Array<{
    id: string
    spec?: string
    unit?: string
    unit_price?: number
    variant_name?: string
    cover_image?: string
  }>,
) {
  return request<CatalogVariant[]>(`/api/v1/catalog/products/${productId}/variants`, {
    method: 'PUT',
    auth: true,
    data: { variants },
  })
}

export function createCatalogProduct(body: Partial<CatalogProduct> & { canonical_name: string }) {
  return request<CatalogProduct>('/api/v1/catalog/products', {
    method: 'POST',
    data: body as Record<string, unknown>,
    auth: true,
  })
}

export function updateCatalogProduct(id: string, body: Partial<CatalogProduct>) {
  return request<CatalogProduct>(`/api/v1/catalog/products/${id}`, {
    method: 'PUT',
    data: body as Record<string, unknown>,
    auth: true,
  })
}

export function deleteCatalogProduct(id: string) {
  return request<void>(`/api/v1/catalog/products/${id}`, { method: 'DELETE', auth: true })
}

export function fetchProductAliases(productId: string) {
  return request<CatalogAlias[]>(`/api/v1/catalog/products/${productId}/aliases`, { auth: true })
}

export function addProductAlias(productId: string, alias: string) {
  return request<CatalogAlias>(`/api/v1/catalog/products/${productId}/aliases`, {
    method: 'POST',
    data: { alias },
    auth: true,
  })
}

export function fetchCatalogListings(catalogId?: string) {
  const q = catalogId ? `?catalog_id=${encodeURIComponent(catalogId)}` : ''
  return request<CatalogListing[]>(`/api/v1/catalog/listings${q}`, { auth: true })
}

export function createCatalogListing(body: {
  catalog_id: string
  list_price?: number
  max_total_qty?: number
  max_qty_per_user?: number
  status?: string
  announcement?: string
  pickup_note?: string
  chat_id?: string
}) {
  return request<CatalogListing>('/api/v1/catalog/listings', {
    method: 'POST',
    data: body as Record<string, unknown>,
    auth: true,
  })
}

export function closeCatalogListing(id: string) {
  return request<CatalogListing>(`/api/v1/catalog/listings/${id}`, {
    method: 'PUT',
    data: { status: 'closed' },
    auth: true,
  })
}

export function fetchRecentAnnouncements(limit = 30) {
  return request<CatalogAnnouncementSummary[]>(
    `/api/v1/catalog/announcements?limit=${limit}`,
    { auth: true },
  )
}

export function previewAnnouncementFromChat(params: {
  canonical_name?: string
  message_id?: string
}) {
  const parts: string[] = []
  if (params.canonical_name) {
    parts.push(`canonical_name=${encodeURIComponent(params.canonical_name)}`)
  }
  if (params.message_id) {
    parts.push(`message_id=${encodeURIComponent(params.message_id)}`)
  }
  const q = parts.length ? `?${parts.join('&')}` : ''
  return request<CatalogAnnouncementPreview>(
    `/api/v1/catalog/announcements/preview${q}`,
    { auth: true, timeout: 120_000 },
  )
}

export function fetchCatalogSyncSettings() {
  return request<CatalogSyncSettings>('/api/v1/catalog/sync-settings', { auth: true })
}

export function updateCatalogSyncSettings(enabled: boolean) {
  return request<CatalogSyncSettings>('/api/v1/catalog/sync-settings', {
    method: 'PUT',
    data: { enabled },
    auth: true,
    timeout: 180_000,
  })
}

export function runCatalogSync(lookbackHours = 72) {
  return request<CatalogSyncRunResult>(
    `/api/v1/catalog/sync/run?lookback_hours=${lookbackHours}`,
    { method: 'POST', auth: true, timeout: 180_000 },
  )
}

export function fetchCatalogSyncLogs(limit = 50, offset = 0) {
  return request<CatalogSyncLog[]>(
    `/api/v1/catalog/sync/logs?limit=${limit}&offset=${offset}`,
    { auth: true },
  )
}
