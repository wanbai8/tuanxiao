import { API_BASE_URL, DEMO_TOKEN, IS_DEMO_MODE, TOKEN_KEY } from '@/config'

export type ReparseProgressMsg = {
  total: number
  done: number
  pending: number
  status: 'running' | 'done' | 'error'
  from: string
  to: string
}

function wsUrl(): string {
  const token = (IS_DEMO_MODE ? DEMO_TOKEN : uni.getStorageSync(TOKEN_KEY)) as string
  const wsBase = API_BASE_URL.replace(/^http/i, 'ws')
  return `${wsBase}/api/v1/stats/reparse/ws?token=${encodeURIComponent(token)}`
}

/** 订阅重置重跑进度；返回 close。连接失败时调 onFail。 */
export function connectReparseProgress(handlers: {
  onProgress: (msg: ReparseProgressMsg) => void
  onFail?: () => void
}): () => void {
  let closed = false
  const url = wsUrl()

  const applyMsg = (raw: string) => {
    try {
      handlers.onProgress(JSON.parse(raw) as ReparseProgressMsg)
    } catch {
      /* ignore malformed */
    }
  }

  let task: UniApp.SocketTask | null = null
  try {
    task = uni.connectSocket({
      url,
      fail: () => {
        if (!closed) handlers.onFail?.()
      },
    })
  } catch {
    handlers.onFail?.()
    return () => {}
  }

  if (!task || typeof task.onMessage !== 'function') {
    handlers.onFail?.()
    return () => {}
  }

  task.onMessage((res) => applyMsg(res.data as string))
  task.onError(() => {
    if (!closed) handlers.onFail?.()
  })
  return () => {
    closed = true
    task?.close({})
  }
}
