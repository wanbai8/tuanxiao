import type { PendingUser } from '@/types/business'

export const MOCK_PENDING_USERS: PendingUser[] = [
  {
    id: 'u-p1',
    nickname: '李团长',
    avatar_url: '',
    phone: '13812345678',
    status: 'pending',
    applied_at: '2026-06-23T09:30:00',
  },
  {
    id: 'u-p2',
    nickname: '王合伙人',
    avatar_url: '',
    phone: '13987654321',
    status: 'pending',
    applied_at: '2026-06-22T16:20:00',
  },
  {
    id: 'u-a1',
    nickname: '张团长',
    avatar_url: '',
    phone: '13600001111',
    status: 'active',
    applied_at: '2026-06-20T10:00:00',
  },
  {
    id: 'u-r1',
    nickname: '测试账号',
    avatar_url: '',
    phone: '13500002222',
    status: 'rejected',
    applied_at: '2026-06-18T14:00:00',
  },
]
