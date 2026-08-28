import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'Login', component: () => import('@/views/login/LoginView.vue'), meta: { requiresAuth: false } },
  { path: '/', redirect: '/dashboard' },
  { path: '/dashboard', name: 'Dashboard', component: () => import('@/views/dashboard/DashboardView.vue'), meta: { requiresAuth: true } },
  { path: '/ticket/list', name: 'Tickets', component: () => import('@/views/ticket/TicketManagement.vue'), meta: { requiresAuth: true } },
  { path: '/ticket/detail/:id', name: 'TicketDetail', component: () => import('@/views/ticket/TicketDetail.vue'), meta: { requiresAuth: true } },
  { path: '/order/list', name: 'Orders', component: () => import('@/views/order/OrderManagement.vue'), meta: { requiresAuth: true } },
  { path: '/order/detail/:id', name: 'AdminOrderDetail', component: () => import('@/views/order/OrderDetail.vue'), meta: { requiresAuth: true } },
  { path: '/knowledge/list', name: 'Knowledge', component: () => import('@/views/knowledge/KnowledgeManagement.vue'), meta: { requiresAuth: true } },
  { path: '/knowledge/add', name: 'KnowledgeAdd', component: () => import('@/views/knowledge/KnowledgeAdd.vue'), meta: { requiresAuth: true } },
  { path: '/knowledge/drafts', name: 'KnowledgeDrafts', component: () => import('@/views/knowledge/DraftReview.vue'), meta: { requiresAuth: true } },
  { path: '/user/list', name: 'Users', component: () => import('@/views/user/UserManagement.vue'), meta: { requiresAuth: true } },
  { path: '/audit/list', name: 'AuditLogs', component: () => import('@/views/audit/AuditLog.vue'), meta: { requiresAuth: true } },
  { path: '/operations', name: 'Operations', component: () => import('@/views/operations/OperationsCenter.vue'), meta: { requiresAuth: true } },
]

const router = createRouter({ history: createWebHistory(import.meta.env.BASE_URL), routes })

const TOKEN_KEY = 'ZHISHU_ADMIN_TOKEN'
router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (to.meta.requiresAuth !== false && !token) { next('/login'); return }
  if (to.path === '/login' && token) { next('/dashboard'); return }
  next()
})

export default router
