import { MOCK_BROADCASTS, MOCK_SUBSCRIPTIONS } from './mock-data'
import {
  advanceBroadcastJob,
  getBroadcastJob,
  setBroadcastJob,
} from './mock-broadcast-jobs'
import type { BroadcastJob, BroadcastRecord } from '@/types/business'

export async function fetchRecentBroadcasts(limit = 3): Promise<BroadcastRecord[]> {
  await delay(120)
  return MOCK_BROADCASTS.slice(0, limit)
}

export async function fetchBroadcastHistory(): Promise<BroadcastRecord[]> {
  await delay(150)
  return [...MOCK_BROADCASTS]
}

export async function createBroadcast(params: {
  chat_ids: string[]
  type: 'text' | 'image'
  content: string
}): Promise<BroadcastJob> {
  await delay(200)
  const id = `job-${Date.now()}`
  const items = params.chat_ids.map((chatId) => {
    const sub = MOCK_SUBSCRIPTIONS.find((s) => s.chat_id === chatId)
    return {
      chat_id: chatId,
      chat_name: sub?.name || chatId,
      status: 'pending' as const,
    }
  })
  const job: BroadcastJob = {
    id,
    type: params.type,
    content: params.content,
    status: 'running',
    progress: 0,
    total: items.length,
    items,
    created_at: new Date().toISOString(),
  }
  setBroadcastJob(job)
  return job
}

export async function fetchBroadcastJob(id: string): Promise<BroadcastJob | null> {
  await delay(80)
  let job = getBroadcastJob(id)
  if (!job) return null
  if (job.status === 'running') {
    job = advanceBroadcastJob(id)
  }
  return job
}

export async function retryFailedBroadcast(id: string): Promise<BroadcastJob | null> {
  await delay(150)
  const job = getBroadcastJob(id)
  if (!job) return null
  job.items.forEach((i) => {
    if (i.status === 'failed') {
      i.status = 'pending'
      i.error = undefined
    }
  })
  job.status = 'running'
  setBroadcastJob(job)
  return advanceBroadcastJob(id)
}

function delay(ms: number) {
  return new Promise((r) => setTimeout(r, ms))
}
