import { api } from './http'
import type { UserPublic } from '@/types/settings'

export interface LoginResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: UserPublic
}

export const authApi = {
  login: (username: string, password: string) =>
    api<LoginResponse>('/api/v1/admin/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  me: () => api<UserPublic>('/api/v1/admin/auth/me'),
}
