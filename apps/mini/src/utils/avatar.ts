import { API_BASE_URL, DEMO_TOKEN, IS_DEMO_MODE, TOKEN_KEY } from '@/config'

/** 拼接可给 <image> 直接加载的头像 URL（附带 access_token）。 */
export function resolveAvatarUrl(path?: string | null): string {
  const raw = path?.trim()
  if (!raw) return ''
  if (raw.startsWith('http://') || raw.startsWith('https://')) return raw
  const token = IS_DEMO_MODE ? DEMO_TOKEN : (uni.getStorageSync(TOKEN_KEY) as string)
  const base = `${API_BASE_URL}${raw}`
  if (!token) return base
  const sep = base.includes('?') ? '&' : '?'
  return `${base}${sep}access_token=${encodeURIComponent(token)}`
}
