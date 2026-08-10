import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'Login', component: () => import('@/views/login/LoginView.vue'), meta: { requiresAuth: false } },
  { path: '/register', name: 'Register', component: () => import('@/views/login/RegisterView.vue'), meta: { requiresAuth: false } },
  { path: '/', name: 'Home', component: () => import('@/views/home/HomeView.vue'), meta: { requiresAuth: true } },
  { path: '/ticket/submit', name: 'TicketSubmit', component: () => import('@/views/ticket/TicketSubmit.vue'), meta: { requiresAuth: true } },
  { path: '/ticket/list', name: 'TicketList', component: () => import('@/views/ticket/TicketList.vue'), meta: { requiresAuth: true } },
  { path: '/ticket/detail/:id', name: 'TicketDetail', component: () => import('@/views/ticket/TicketDetail.vue'), meta: { requiresAuth: true } },
  { path: '/order/list', name: 'OrderList', component: () => import('@/views/order/OrderList.vue'), meta: { requiresAuth: true } },
  { path: '/order/detail/:id', name: 'OrderDetail', component: () => import('@/views/order/OrderDetail.vue'), meta: { requiresAuth: true } },
  { path: '/payment/:orderId', name: 'Payment', component: () => import('@/views/order/PaymentPage.vue'), meta: { requiresAuth: true } },
  { path: '/payment/success', name: 'PaymentSuccess', component: () => import('@/views/order/PaymentSuccess.vue'), meta: { requiresAuth: true } },
  { path: '/profile', name: 'Profile', component: () => import('@/views/profile/ProfileView.vue'), meta: { requiresAuth: true } },
]

const router = createRouter({ history: createWebHistory(import.meta.env.BASE_URL), routes })

const TOKEN_KEY = 'ZHISHU_CLIENT_TOKEN'
router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (to.meta.requiresAuth !== false && !token) { next('/login'); return }
  if (to.path === '/login' && token) { next('/'); return }
  next()
})

export default router
