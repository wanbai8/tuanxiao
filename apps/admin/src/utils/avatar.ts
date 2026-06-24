import { getAccessToken } from '@/constants/auth'

/** 管理端 img / el-avatar 加载受保护头像。 */
export function resolveAvatarUrl(path?: string | null): string {
  const raw = path?.trim()
  if (!raw) return ''
  if (raw.startsWith('http://') || raw.startsWith('https://')) return raw
  const token = getAccessToken()
  const base = raw.startsWith('/api/') ? raw : `/api/v1${raw.startsWith('/') ? raw : `/${raw}`}`
  if (!token) return base
  const sep = base.includes('?') ? '&' : '?'
  return `${base}${sep}access_token=${encodeURIComponent(token)}`
}
