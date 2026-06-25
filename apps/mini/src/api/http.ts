import { API_BASE_URL, DEMO_TOKEN, IS_DEMO_MODE, TOKEN_KEY } from '@/config'
import { clearAuthSession, goLogin, goPending } from '@/utils/auth-guard'
import { useUserStore } from '@/stores/user'

export class ApiError extends Error {
  status: number
  constructor(message: string, status = 0) {
    super(message)
    this.status = status
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  data?: Record<string, unknown>
  auth?: boolean
  /** 有 token 则带上，无 token 不跳转登录 */
  optionalAuth?: boolean
  /** 毫秒，默认 60s；搜群等慢接口可传更大值 */
  timeout?: number
}

const DEFAULT_TIMEOUT_MS = 60_000

export function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', data, auth = false, optionalAuth = false, timeout = DEFAULT_TIMEOUT_MS } = options
  const header: Record<string, string> = {
    'Content-Type': 'application/json',
  }
  const token = IS_DEMO_MODE ? DEMO_TOKEN : uni.getStorageSync(TOKEN_KEY)
  if (auth || optionalAuth) {
    if (auth && !token) {
      goLogin()
      return Promise.reject(new ApiError('未登录', 401))
    }
    if (token) header.Authorization = `Bearer ${token}`
  }

  return new Promise((resolve, reject) => {
    uni.request({
      url: `${API_BASE_URL}${path}`,
      method,
      data,
      header,
      timeout,
      success: (res) => {
        const status = res.statusCode || 0
        const body = res.data as T & { detail?: string }
        if (status >= 200 && status < 300) {
          resolve(body as T)
          return
        }
        const msg =
          typeof body === 'object' && body && 'detail' in body && body.detail
            ? String(body.detail)
            : `请求失败 (${status})`
        if (
          (status === 402 || status === 403) &&
          typeof body === 'object' &&
          body &&
          String(body.detail || '').includes('试用')
        ) {
          goPending()
        } else if (status === 401) {
          if (!IS_DEMO_MODE) {
            clearAuthSession()
            useUserStore().$patch({ token: '', user: null })
            goLogin()
          }
        }
        reject(new ApiError(msg, status))
      },
      fail: (err) => {
        const em = (err as { errMsg?: string })?.errMsg || ''
        if (em.includes('timeout') || em.includes('超时')) {
          reject(new ApiError('请求超时，请确认后端已启动且微信会话读取未卡住', 0))
          return
        }
        reject(new ApiError('网络连接失败，请检查服务是否启动', 0))
      },
    })
  })
}
