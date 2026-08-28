<template>
  <div class="app-layout role-engineer">
    <!-- 侧边栏 -->
    <aside class="app-sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="sidebar-brand">
        <div class="brand-icon"><el-icon :size="18"><Setting /></el-icon></div>
        <div v-show="!sidebarCollapsed" class="brand-copy">
          <span class="brand-text">智枢售后服务平台</span>
          <span class="brand-subtitle">工程师工作台</span>
        </div>
      </div>

      <nav class="sidebar-nav">
        <div class="sidebar-section">
          <div class="sidebar-section-title" v-show="!sidebarCollapsed">工作台</div>
          <div
            v-for="item in navItems"
            :key="item.path"
            class="sidebar-item"
            :class="{ active: item.active }"
            @click="$router.push(item.path)"
          >
            <el-icon class="item-icon"><component :is="item.icon" /></el-icon>
            <span v-show="!sidebarCollapsed" class="item-label">{{ item.label }}</span>
            <span v-if="item.badge && !sidebarCollapsed" class="item-badge">{{ item.badge }}</span>
          </div>
        </div>
      </nav>

      <div class="sidebar-footer">
        <div class="sidebar-user" @click="router.push('/dashboard')">
          <div class="user-avatar" style="background:var(--color-primary)">{{ avatarText }}</div>
          <div v-show="!sidebarCollapsed" class="user-info">
            <div class="user-name">{{ userStore.userInfo?.realName || '工程师' }}</div>
            <div class="user-role">服务工程师</div>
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
          <transition name="slide-up" mode="out-in">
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
import { Odometer, Tickets, Reading, Fold, Expand, SwitchButton, User, List, Document, Setting } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const sidebarCollapsed = ref(false)

interface NavItem {
  path: string
  label: string
  icon: ReturnType<typeof markRaw>
  active: boolean
  badge?: string | number
}

const avatarText = computed(() => (userStore.userInfo?.realName || '工').charAt(0))

const navItems = computed<NavItem[]>(() => {
  const p = route.path
  return [
    { path: '/dashboard', label: '工作台', icon: markRaw(Odometer), active: p === '/dashboard' },
    { path: '/dispatches', label: '待报价工单', icon: markRaw(Document), active: p.startsWith('/dispatches') },
    { path: '/ticket/list', label: '工单列表', icon: markRaw(Tickets), active: p === '/ticket/list' || p.startsWith('/ticket/') },
    { path: '/quotation/list', label: '我的报价', icon: markRaw(List), active: p === '/quotation/list' },
    { path: '/knowledge', label: '知识库', icon: markRaw(Reading), active: p === '/knowledge' },
    { path: '/profile', label: '个人设置', icon: markRaw(User), active: p === '/profile' },
  ]
})

const currentPageTitle = computed(() => {
  if (route.path === '/dashboard') return '工作台'
  if (route.path.startsWith('/dispatches')) return '待报价工单'
  if (route.path === '/ticket/list') return '工单列表'
  if (route.path === '/quotation/list') return '我的报价'
  if (route.path === '/knowledge') return '知识库'
  if (route.path === '/profile') return '个人设置'
  if (route.path.includes('/ticket/detail/')) return '工单详情'
  return '智枢工程师'
})


function handleCommand(cmd: string) {
  if (cmd === 'logout') { userStore.logout(); router.push('/login') }
}
</script>

<style scoped>
.header-avatar { cursor: pointer; display: flex; align-items: center; }
</style>
