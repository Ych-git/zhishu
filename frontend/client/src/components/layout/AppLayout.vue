<template>
  <div class="app-layout role-client">
    <!-- 侧边栏 -->
    <aside class="app-sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="sidebar-brand">
        <div class="brand-icon"><el-icon :size="18"><Monitor /></el-icon></div>
        <div v-show="!sidebarCollapsed" class="brand-copy">
          <span class="brand-text">智枢售后服务平台</span>
          <span class="brand-subtitle">专业 · 现代 · 高效</span>
        </div>
      </div>

      <nav class="sidebar-nav">
        <div class="sidebar-section">
          <div class="sidebar-section-title" v-show="!sidebarCollapsed">导航</div>
          <div
            v-for="item in navItems"
            :key="item.path"
            class="sidebar-item"
            :class="{ active: item.active }"
            @click="navigate(item.path)"
          >
            <el-icon class="item-icon"><component :is="item.icon" /></el-icon>
            <span v-show="!sidebarCollapsed" class="item-label">{{ item.label }}</span>
          </div>
        </div>
      </nav>

      <div class="sidebar-footer">
        <div class="sidebar-user" @click="$router.push('/profile')">
          <div class="user-avatar">{{ avatarText }}</div>
          <div v-show="!sidebarCollapsed" class="user-info">
            <div class="user-name">{{ userStore.userInfo?.realName || '用户' }}</div>
            <div class="user-role">客户</div>
          </div>
        </div>
      </div>
    </aside>

    <!-- 主内容区 -->
    <div class="app-main">
      <header class="app-header">
        <div class="header-left">
          <el-icon
            class="collapse-btn"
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
          <el-button v-if="route.path !== '/ticket/submit'" type="primary" :icon="Plus" @click="router.push('/ticket/submit')">提交报修</el-button>
          <el-dropdown trigger="click" @command="handleCommand">
            <div class="header-avatar">
              <el-avatar :size="32" style="background:var(--color-primary)">{{ avatarText }}</el-avatar>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile"><el-icon><User /></el-icon> 个人中心</el-dropdown-item>
                <el-dropdown-item command="logout" divided><el-icon><SwitchButton /></el-icon> 退出登录</el-dropdown-item>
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
import {
  HomeFilled, DocumentAdd, Tickets, Goods, User,
  Fold, Expand, SwitchButton, Monitor, Plus
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const sidebarCollapsed = ref(window.innerWidth <= 900)

const avatarText = computed(() => {
  const name = userStore.userInfo?.realName || '用'
  return name.charAt(0)
})

const navItems = computed(() => {
  const p = route.path
  return [
    { path: '/', label: '首页', icon: markRaw(HomeFilled), active: p === '/' },
    { path: '/ticket/submit', label: '提交报修', icon: markRaw(DocumentAdd), active: p === '/ticket/submit' },
    { path: '/ticket/list', label: '我的工单', icon: markRaw(Tickets), active: p === '/ticket/list' || p.startsWith('/ticket/detail/') },
    { path: '/order/list', label: '我的订单', icon: markRaw(Goods), active: p === '/order/list' || p.startsWith('/order/') || p.startsWith('/payment/') },
    { path: '/profile', label: '个人中心', icon: markRaw(User), active: p === '/profile' },
  ]
})

const currentPageTitle = computed(() => {
  const map: Record<string, string> = {
    '/': '首页',
    '/ticket/submit': '提交报修',
    '/ticket/list': '我的工单',
    '/order/list': '我的订单',
    '/profile': '个人中心',
  }
  if (route.path.startsWith('/ticket/detail/')) return '工单详情'
  if (route.path.startsWith('/order/detail/')) return '订单详情'
  if (route.path.startsWith('/payment/')) return '支付'
  return map[route.path] || '智枢'
})


function handleCommand(cmd: string) {
  if (cmd === 'profile') router.push('/profile')
  if (cmd === 'logout') { userStore.logout(); router.push('/login') }
}

function navigate(path: string) {
  router.push(path)
  if (window.innerWidth <= 900) sidebarCollapsed.value = true
}
</script>

<style scoped>
.collapse-btn {
  transition: var(--transition);
}
.collapse-btn:hover {
  color: var(--color-primary) !important;
}
.header-avatar {
  cursor: pointer;
  display: flex;
  align-items: center;
}
</style>
