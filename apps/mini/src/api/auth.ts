import { request } from './http'

export interface UserInfo {
  id: string
  nickname: string
  avatar_url: string
  phone: string
  role: string
  status: 'pending' | 'active' | 'rejected' | string
}

export interface WxLoginResult {
  access_token: string
  token_type: string
  expires_in: number
  user: UserInfo
}

export function wxLogin(code: string) {
  return request<WxLoginResult>('/api/v1/auth/wx-login', {
    method: 'POST',
    data: { code },
  })
}

export function fetchMe() {
  return request<UserInfo>('/api/v1/users/me', { auth: true })
}
