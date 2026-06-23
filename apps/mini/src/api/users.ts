import { MOCK_PENDING_USERS } from './mock-users'
import type { PendingUser } from '@/types/business'

export async function fetchPendingUsers(status?: PendingUser['status']): Promise<PendingUser[]> {
  await delay(120)
  if (!status) return [...MOCK_PENDING_USERS]
  return MOCK_PENDING_USERS.filter((u) => u.status === status)
}

export async function approveUser(id: string, approved: boolean): Promise<void> {
  await delay(150)
  const user = MOCK_PENDING_USERS.find((u) => u.id === id)
  if (user) user.status = approved ? 'active' : 'rejected'
}

function delay(ms: number) {
  return new Promise((r) => setTimeout(r, ms))
}
