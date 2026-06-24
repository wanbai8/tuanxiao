import { request } from './http'

export interface UserInfo {
  id: string
  nickname: string
  avatar_url: string
  phone: string
  role: string
  status: 'pending' | 'active' | 'rejected' | string
  trial_ends_at?: string | null
  trial_active?: boolean
  trial_days_remaining?: number | null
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

/** 微信静默凭证（无需用户点击授权按钮） */
export function getWxLoginCode(): Promise<string> {
  return new Promise((resolve, reject) => {
    uni.login({
      provider: 'weixin',
      success: (res) => {
        if (res.code) resolve(res.code)
        else reject(new Error('未获取到微信登录凭证'))
      },
      fail: (err) => reject(err),
    })
  })
}
