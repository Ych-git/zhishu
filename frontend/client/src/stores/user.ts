import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api/auth'

const TOKEN_KEY = 'ZHISHU_CLIENT_TOKEN'
const USER_KEY = 'ZHISHU_CLIENT_USER'

interface UserInfo {
  id: string
  username: string
  realName: string
  role: string
  phone?: string | null
  email?: string | null
}

export const useUserStore = defineStore('user', () => {
  const token = ref<string | null>(localStorage.getItem(TOKEN_KEY))
  const refreshToken = ref<string | null>(null)
  const userInfo = ref<UserInfo | null>(null)

  const isLoggedIn = computed(() => !!token.value)

  function setAuth(accessToken: string, refresh: string) {
    token.value = accessToken
    refreshToken.value = refresh
    localStorage.setItem(TOKEN_KEY, accessToken)
  }

  function setUserInfo(info: UserInfo) {
    userInfo.value = info
    localStorage.setItem(USER_KEY, JSON.stringify(info))
  }

  function restoreSession() {
    const savedUser = localStorage.getItem(USER_KEY)
    if (savedUser) {
      try {
        userInfo.value = JSON.parse(savedUser)
      } catch {
        localStorage.removeItem(USER_KEY)
      }
    }
  }

  /** 从 localStorage 恢复后，请求 /auth/me 刷新最新用户数据 */
interface MeResponse { data: { id: string; username: string; real_name: string; role: string; phone?: string | null; email?: string | null } }

  async function fetchCurrentUser() {
    if (!token.value) return
    try {
      const res = await authApi.getMe() as MeResponse
      if (res?.data) {
        const u = res.data
        const info: UserInfo = {
          id: u.id,
          username: u.username,
          realName: u.real_name,
          role: u.role,
          phone: u.phone,
          email: u.email,
        }
        userInfo.value = info
        localStorage.setItem(USER_KEY, JSON.stringify(info))
      }
    } catch {
      // token 失效等场景，静默处理（路由守卫会拦截）
    }
  }

  function logout() {
    token.value = null
    refreshToken.value = null
    userInfo.value = null
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  }

  return {
    token,
    refreshToken,
    userInfo,
    isLoggedIn,
    setAuth,
    setUserInfo,
    restoreSession,
    fetchCurrentUser,
    logout,
  }
})
