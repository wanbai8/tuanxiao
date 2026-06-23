import type { BroadcastJob } from '@/types/business'

const jobs = new Map<string, BroadcastJob>()

export function getBroadcastJob(id: string) {
  return jobs.get(id)
}

export function setBroadcastJob(job: BroadcastJob) {
  jobs.set(job.id, job)
}

export function advanceBroadcastJob(id: string): BroadcastJob | null {
  const job = jobs.get(id)
  if (!job || job.status === 'completed') return job || null

  const next = job.items.find((i) => i.status === 'pending' || i.status === 'sending')
  if (next) {
    if (next.status === 'pending') next.status = 'sending'
    else {
      next.status = next.chat_id === 'chat-fail' ? 'failed' : 'success'
      if (next.status === 'failed') next.error = '未找到群聊'
      job.progress += 1
    }
  }

  const remaining = job.items.some((i) => i.status === 'pending' || i.status === 'sending')
  if (!remaining) job.status = 'completed'

  jobs.set(id, { ...job })
  return jobs.get(id)!
}
