<template>
  <div class="app-layout role-admin">
    <!-- 侧边栏 -->
    <aside class="app-sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="sidebar-brand">
        <div class="brand-icon"><el-icon :size="18"><DataAnalysis /></el-icon></div>
        <div v-show="!sidebarCollapsed" class="brand-copy">
          <span class="brand-text">智枢售后服务平台</span>
          <span class="brand-subtitle">管理后台</span>
        </div>
      </div>

      <nav class="sidebar-nav">
        <div class="sidebar-section">
          <div class="sidebar-section-title" v-show="!sidebarCollapsed">管理</div>
          <div
            v-for="item in navItems"
            :key="item.path"
            class="sidebar-item"
            :class="{ active: item.active }"
            @click="$router.push(item.path)"
          >
            <el-icon class="item-icon"><component :is="item.icon" /></el-icon>
            <span v-show="!sidebarCollapsed" class="item-label">{{ item.label }}</span>
          </div>
        </div>
      </nav>

      <div class="sidebar-footer">
        <div class="sidebar-user">
          <div class="user-avatar" style="background:var(--color-primary)">{{ avatarText }}</div>
          <div v-show="!sidebarCollapsed" class="user-info">
            <div class="user-name">{{ userStore.userInfo?.realName || '管理员' }}</div>
            <div class="user-role">系统管理员</div>
          </div>
        </div>
      </div>
    </aside>

    <!-- 主内容区 -->
    <div class="app-main">
      <header class="app-header">
        <div class="header-left">
          <el-icon
            :size="20"
            @click="sidebarCollapsed = !sidebarCollapsed"
            style="cursor:pointer;color:var(--text-secondary)"
          >
            <Fold v-if="!sidebarCollapsed" />
            <Expand v-else />
          </el-icon>
          <div class="header-breadcrumb">
            <span class="current">{{ currentPageTitle }}</span>
          </div>
        </div>
        <div class="header-right">
          <el-dropdown trigger="click" @command="handleCommand">
            <el-avatar :size="32" style="background:var(--color-primary);cursor:pointer">{{ avatarText }}</el-avatar>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="logout"><el-icon><SwitchButton /></el-icon> 退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="app-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" :key="route.path" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, markRaw } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import {
  Odometer, Tickets, Goods, Collection,
  User, Document, DataAnalysis, Setting,
  Fold, Expand, SwitchButton
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const sidebarCollapsed = ref(false)

const avatarText = computed(() => (userStore.userInfo?.realName || '管').charAt(0))

const navItems = computed(() => {
  const p = route.path
  const active = (path: string, parent?: string) => {
    if (p === path) return true
    if (parent && p.startsWith(parent)) return true
    return false
  }
  return [
    { path: '/dashboard', label: '仪表盘', icon: markRaw(Odometer), active: p === '/dashboard' },
    { path: '/ticket/list', label: '工单管理', icon: markRaw(Tickets), active: active('/ticket/list', '/ticket/') },
    { path: '/order/list', label: '订单管理', icon: markRaw(Goods), active: active('/order/list', '/order/') },
    { path: '/knowledge/list', label: '知识库管理', icon: markRaw(Collection), active: p === '/knowledge/list' || p === '/knowledge/add' || p.startsWith('/knowledge/detail/') },
    { path: '/knowledge/drafts', label: '知识候选审核', icon: markRaw(Document), active: p === '/knowledge/drafts' },
    { path: '/user/list', label: '用户管理', icon: markRaw(User), active: p === '/user/list' },
    { path: '/audit/list', label: '审计日志', icon: markRaw(Document), active: p === '/audit/list' },
    { path: '/operations', label: '运行中心', icon: markRaw(Setting), active: p === '/operations' },
  ]
})

const currentPageTitle = computed(() => {
  const map: Record<string, string> = {
    '/dashboard': '仪表盘',
    '/ticket/list': '工单管理',
    '/order/list': '订单管理',
    '/knowledge/list': '知识库管理',
    '/user/list': '用户管理',
    '/audit/list': '审计日志',
    '/operations': '运行中心',
  }
  if (route.path.includes('/ticket/detail/')) return '工单详情'
  if (route.path.includes('/order/detail/')) return '订单详情'
  if (route.path.includes('/knowledge/add')) return '新建文章'
  if (route.path.includes('/knowledge/drafts')) return '知识候选审核'
  return map[route.path] || '管理后台'
})


function handleCommand(cmd: string) {
  if (cmd === 'logout') { userStore.logout(); router.push('/login') }
}
</script>
