import { API_BASE_URL, DEMO_TOKEN, IS_DEMO_MODE, TOKEN_KEY } from '@/config'

export type ReparseProgressMsg = {
  total: number
  done: number
  pending: number
  status: 'running' | 'done' | 'error'
  from: string
  to: string
}

/** 订阅重置重跑进度；返回 close 函数。连接失败时调 onFail（可降级轮询）。 */
export function connectReparseProgress(handlers: {
  onProgress: (msg: ReparseProgressMsg) => void
  onFail?: () => void
}): () => void {
  const token = (IS_DEMO_MODE ? DEMO_TOKEN : uni.getStorageSync(TOKEN_KEY)) as string
  const wsBase = API_BASE_URL.replace(/^http/i, 'ws')
  const url = `${wsBase}/api/v1/stats/reparse/ws?token=${encodeURIComponent(token)}`
  let closed = false
  const task = uni.connectSocket({
    url,
    fail: () => {
      if (!closed) handlers.onFail?.()
    },
  })
  task.onMessage((res) => {
    try {
      const msg = JSON.parse(res.data as string) as ReparseProgressMsg
      handlers.onProgress(msg)
    } catch {
      /* ignore malformed */
    }
  })
  task.onError(() => {
    if (!closed) handlers.onFail?.()
  })
  return () => {
    closed = true
    task.close({})
  }
}
