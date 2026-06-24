import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  clearAuth,
  getAccessToken,
  getStoredUser,
  setAccessToken,
  setStoredUser,
  type StoredUser,
} from '@/constants/auth'
import { authApi } from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getAccessToken())
  const user = ref<StoredUser | null>(getStoredUser())

  async function login(username: string, password: string) {
    const res = await authApi.login(username, password)
    setAccessToken(res.access_token)
    setStoredUser({
      id: res.user.id,
      nickname: res.user.nickname,
      role: res.user.role,
      status: res.user.status,
    })
    token.value = res.access_token
    user.value = getStoredUser()
  }

  async function fetchMe() {
    const me = await authApi.me()
    setStoredUser({
      id: me.id,
      nickname: me.nickname,
      role: me.role,
      status: me.status,
    })
    user.value = getStoredUser()
  }

  function logout() {
    clearAuth()
    token.value = ''
    user.value = null
  }

  const isLoggedIn = () => !!token.value

  return { token, user, login, fetchMe, logout, isLoggedIn }
})
