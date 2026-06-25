import { DEMO_TOKEN, IS_DEMO_MODE, REGISTERED_KEY, TOKEN_KEY, USER_KEY } from '@/config'

export const LOGIN_URL = '/pages/auth/login'
export const PENDING_URL = '/pages/auth/pending'

/** 无需登录即可访问的页面 */
const PUBLIC_ROUTES = new Set([
  'pages/auth/login',
  'pages/shop/index',
  'pages/shop/product',
  'pages/shop/checkout',
  'pages/shop/orders',
])

export function isShopRoute(route: string): boolean {
  return route.startsWith('pages/shop/')
}

export function currentRoute(): string {
  const pages = getCurrentPages()
  return pages.length ? String(pages[pages.length - 1].route || '') : ''
}

export function isPublicRoute(route: string): boolean {
  return PUBLIC_ROUTES.has(route)
}

export function needsAuth(url: string): boolean {
  const path = url.replace(/^\//, '').split('?')[0]
  return !PUBLIC_ROUTES.has(path)
}

export function clearAuthSession(): void {
  uni.removeStorageSync(TOKEN_KEY)
  uni.removeStorageSync(USER_KEY)
}

export function goLogin(): void {
  if (IS_DEMO_MODE) return
  if (currentRoute() === 'pages/auth/login') return
  uni.reLaunch({ url: LOGIN_URL })
}

export function goPending(): void {
  if (IS_DEMO_MODE) return
  if (currentRoute() === 'pages/auth/pending') return
  uni.redirectTo({ url: PENDING_URL })
}

export function ensureLoggedIn(): boolean {
  const token = uni.getStorageSync(TOKEN_KEY) as string
  if (!token) {
    goLogin()
    return false
  }
  return true
}

export function installAuthNavigationGuard(): void {
  const guard = (args: { url: string }) => {
    if (IS_DEMO_MODE) return true
    if (!needsAuth(args.url)) return true
    const token = uni.getStorageSync(TOKEN_KEY) as string
    if (token) return true
    const registered = uni.getStorageSync(REGISTERED_KEY)
    if (registered === true || registered === 'true' || registered === 1 || registered === '1') {
      return true
    }
    goLogin()
    return false
  }

  for (const method of ['navigateTo', 'redirectTo', 'switchTab', 'reLaunch'] as const) {
    uni.addInterceptor(method, {
      invoke(args) {
        return guard(args)
      },
    })
  }
}
