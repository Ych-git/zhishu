import type { Router } from 'vue-router'
import { useUserStore } from '@/stores/user'

const TOKEN_KEY = 'ZHISHU_CLIENT_TOKEN'

export function setupRouterGuards(router: Router) {
  router.beforeEach((to, _from, next) => {
    const token = localStorage.getItem(TOKEN_KEY)

    if (to.meta.requiresAuth !== false && !token) {
      next('/login')
      return
    }

    if (to.path === '/login' && token) {
      next('/')
      return
    }

    next()
  })
}
