import { request } from './http'
import type { CatalogListing, CatalogProduct } from '@/types/business'

export function fetchCatalogProducts() {
  return request<CatalogProduct[]>('/api/v1/catalog/products', { auth: true })
}

export function fetchCatalogProduct(id: string) {
  return request<CatalogProduct>(`/api/v1/catalog/products/${id}`, { auth: true })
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

export function addProductAlias(productId: string, alias: string) {
  return request<{ id: string; alias: string }>(`/api/v1/catalog/products/${productId}/aliases`, {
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
