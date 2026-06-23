import { API_BASE_URL, TOKEN_KEY } from '@/config'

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
}

export function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', data, auth = false } = options
  const header: Record<string, string> = {
    'Content-Type': 'application/json',
  }
  if (auth) {
    const token = uni.getStorageSync(TOKEN_KEY)
    if (token) header.Authorization = `Bearer ${token}`
  }

  return new Promise((resolve, reject) => {
    uni.request({
      url: `${API_BASE_URL}${path}`,
      method,
      data,
      header,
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
        reject(new ApiError(msg, status))
      },
      fail: () => reject(new ApiError('网络连接失败，请检查服务是否启动')),
    })
  })
}
