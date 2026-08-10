import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'Login', component: () => import('@/views/login/LoginView.vue'), meta: { requiresAuth: false } },
  { path: '/', redirect: '/dashboard' },
  { path: '/dashboard', name: 'Dashboard', component: () => import('@/views/dashboard/DashboardView.vue'), meta: { requiresAuth: true } },
  { path: '/ticket/list', name: 'Workbench', component: () => import('@/views/ticket/TicketWorkbench.vue'), meta: { requiresAuth: true } },
  { path: '/ticket/detail/:id', name: 'TicketDetail', component: () => import('@/views/ticket/TicketDetail.vue'), meta: { requiresAuth: true } },
  { path: '/dispatches', name: 'Dispatches', component: () => import('@/views/quotation/DispatchesView.vue'), meta: { requiresAuth: true } },
  { path: '/dispatch/ticket/:id', name: 'DispatchTicketDetail', component: () => import('@/views/quotation/DispatchTicketDetail.vue'), meta: { requiresAuth: true } },
  { path: '/quotation/list', name: 'EngineerQuotations', component: () => import('@/views/quotation/QuotationList.vue'), meta: { requiresAuth: true } },
  { path: '/knowledge', name: 'Knowledge', component: () => import('@/views/knowledge/KnowledgeSearch.vue'), meta: { requiresAuth: true } },
  { path: '/profile', name: 'Profile', component: () => import('@/views/profile/ProfileSettings.vue'), meta: { requiresAuth: true } },
]

const router = createRouter({ history: createWebHistory(import.meta.env.BASE_URL), routes })

const TOKEN_KEY = 'ZHISHU_ENGINEER_TOKEN'
router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (to.meta.requiresAuth !== false && !token) { next('/login'); return }
  if (to.path === '/login' && token) { next('/dashboard'); return }
  next()
})

export default router
