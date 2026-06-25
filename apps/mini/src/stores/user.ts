import { defineStore } from 'pinia'
import { fetchMe, getWxLoginCode, wxLogin, type UserInfo } from '@/api/auth'
import { DEMO_TOKEN, IS_DEMO_MODE, REGISTERED_KEY, TOKEN_KEY, USER_KEY } from '@/config'
import { currentRoute, goLogin, goPending, isPublicRoute, isShopRoute } from '@/utils/auth-guard'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: (uni.getStorageSync(TOKEN_KEY) as string) || '',
    user: (uni.getStorageSync(USER_KEY) as UserInfo | null) || null,
    bootstrapped: false,
    silentLoggingIn: false,
  }),
  getters: {
    isLoggedIn: (s) => !!s.token,
    isActive: (s) => s.user?.status === 'active',
    isTrialActive: (s) => s.user?.trial_active !== false,
    isTrialExpired: (s) => s.user?.status === 'active' && s.user?.trial_active === false,
    canUseApp: (s) => s.user?.status === 'active' && s.user?.trial_active !== false,
    isPending: (s) => s.user?.status === 'pending' || s.user?.status === 'rejected',
    isRegistered: () => {
      const v = uni.getStorageSync(REGISTERED_KEY)
      return v === true || v === 'true' || v === 1 || v === '1'
    },
  },
  actions: {
    markRegistered() {
      uni.setStorageSync(REGISTERED_KEY, true)
    },
    persist(token: string, user: UserInfo) {
      this.token = token
      this.user = user
      uni.setStorageSync(TOKEN_KEY, token)
      uni.setStorageSync(USER_KEY, user)
      this.markRegistered()
    },
    clear() {
      this.token = ''
      this.user = null
      uni.removeStorageSync(TOKEN_KEY)
      uni.removeStorageSync(USER_KEY)
    },
    async syncRoute() {
      if (!this.bootstrapped) {
        await this.ensureSession()
      }
      if (IS_DEMO_MODE) {
        if (this.isLoggedIn && currentRoute().startsWith('pages/auth/')) {
          uni.switchTab({ url: '/pages/home/index' })
        }
        return
      }
      const route = currentRoute()
      if (!this.isLoggedIn) {
        if (route && !isPublicRoute(route)) {
          if (isShopRoute(route)) return
          goLogin()
        }
        return
      }
      if (this.canUseApp) {
        if (route.startsWith('pages/auth/')) {
          uni.switchTab({ url: '/pages/home/index' })
        }
        return
      }
      if (route !== 'pages/auth/pending') {
        goPending()
      }
    },
    /** 启动时恢复会话：有效 token → /me；否则老用户静默 wx-login */
    async ensureSession(): Promise<UserInfo | null> {
      if (IS_DEMO_MODE) {
        this.token = DEMO_TOKEN
        uni.setStorageSync(TOKEN_KEY, DEMO_TOKEN)
        this.markRegistered()
        try {
          const user = await fetchMe()
          this.user = user
          uni.setStorageSync(USER_KEY, user)
        } catch {
          this.user = null
        }
        this.bootstrapped = true
        return this.user
      }

      if (this.token) {
        try {
          const user = await fetchMe()
          this.user = user
          uni.setStorageSync(USER_KEY, user)
          this.markRegistered()
          this.bootstrapped = true
          return user
        } catch {
          this.token = ''
          this.user = null
          uni.removeStorageSync(TOKEN_KEY)
          uni.removeStorageSync(USER_KEY)
        }
      }

      if (this.isRegistered) {
        const user = await this.silentLogin()
        this.bootstrapped = true
        return user
      }

      this.bootstrapped = true
      return null
    },
    async silentLogin(): Promise<UserInfo | null> {
      if (this.silentLoggingIn) return this.user
      this.silentLoggingIn = true
      try {
        const code = await getWxLoginCode()
        const user = await this.loginWithCode(code)
        return user
      } catch {
        return null
      } finally {
        this.silentLoggingIn = false
      }
    },
    async loginWithCode(code: string) {
      const res = await wxLogin(code)
      this.persist(res.access_token, res.user)
      return res.user
    },
    routeAfterLogin(user: UserInfo) {
      if (user.status === 'active' && user.trial_active !== false) {
        uni.switchTab({ url: '/pages/home/index' })
      } else {
        goPending()
      }
    },
  },
})
