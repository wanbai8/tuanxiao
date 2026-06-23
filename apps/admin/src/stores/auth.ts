import { defineStore } from 'pinia'
import { ref } from 'vue'
import { clearAdminToken, getAdminToken, setAdminToken } from '@/constants/auth'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getAdminToken())

  function login(adminToken: string) {
    setAdminToken(adminToken)
    token.value = adminToken
  }

  function logout() {
    clearAdminToken()
    token.value = ''
  }

  const isLoggedIn = () => !!token.value

  return { token, login, logout, isLoggedIn }
})
