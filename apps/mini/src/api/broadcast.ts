import { request } from './http'
import type { BroadcastJob, BroadcastRecord } from '@/types/business'

export async function fetchRecentBroadcasts(limit = 3): Promise<BroadcastRecord[]> {
  const res = await request<{ items: BroadcastRecord[] }>(
    `/api/v1/broadcasts?limit=${limit}`,
    { auth: true },
  )
  return res.items
}

export async function fetchBroadcastHistory(): Promise<BroadcastRecord[]> {
  const res = await request<{ items: BroadcastRecord[] }>('/api/v1/broadcasts?limit=50', {
    auth: true,
  })
  return res.items
}

export async function createBroadcast(params: {
  chat_ids: string[]
  type: 'text' | 'image'
  content: string
  image_url?: string
}): Promise<BroadcastJob> {
  return request<BroadcastJob>('/api/v1/broadcasts', {
    method: 'POST',
    auth: true,
    data: params,
  })
}

export async function fetchBroadcastJob(id: string): Promise<BroadcastJob | null> {
  try {
    return await request<BroadcastJob>(`/api/v1/broadcasts/${id}`, { auth: true })
  } catch {
    return null
  }
}

export async function retryFailedBroadcast(id: string): Promise<BroadcastJob | null> {
  try {
    return await request<BroadcastJob>(`/api/v1/broadcasts/${id}/retry`, {
      method: 'POST',
      auth: true,
    })
  } catch {
    return null
  }
}
