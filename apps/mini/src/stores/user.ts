import { defineStore } from 'pinia'
import { fetchMe, wxLogin, type UserInfo } from '@/api/auth'
import { TOKEN_KEY, USER_KEY } from '@/config'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: (uni.getStorageSync(TOKEN_KEY) as string) || '',
    user: (uni.getStorageSync(USER_KEY) as UserInfo | null) || null,
    bootstrapped: false,
  }),
  getters: {
    isLoggedIn: (s) => !!s.token,
    isActive: (s) => s.user?.status === 'active',
    isPending: (s) => s.user?.status === 'pending' || s.user?.status === 'rejected',
  },
  actions: {
    persist(token: string, user: UserInfo) {
      this.token = token
      this.user = user
      uni.setStorageSync(TOKEN_KEY, token)
      uni.setStorageSync(USER_KEY, user)
    },
    clear() {
      this.token = ''
      this.user = null
      uni.removeStorageSync(TOKEN_KEY)
      uni.removeStorageSync(USER_KEY)
    },
    async loginWithCode(code: string) {
      const res = await wxLogin(code)
      this.persist(res.access_token, res.user)
      return res.user
    },
    async bootstrap() {
      if (!this.token) {
        this.bootstrapped = true
        return null
      }
      try {
        const user = await fetchMe()
        this.user = user
        uni.setStorageSync(USER_KEY, user)
        return user
      } catch {
        this.clear()
        return null
      } finally {
        this.bootstrapped = true
      }
    },
    routeAfterLogin(user: UserInfo) {
      if (user.status === 'active') {
        uni.switchTab({ url: '/pages/home/index' })
      } else {
        uni.redirectTo({ url: '/pages/auth/pending' })
      }
    },
  },
})
