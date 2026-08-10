<template>
  <div class="home-page">
    <!-- 欢迎横幅 -->
    <div class="welcome-banner animate-in">
      <div class="welcome-content">
        <h1>你好，{{ userStore.userInfo?.realName || '用户' }}</h1>
        <p>欢迎使用智枢售后服务平台，有任何设备问题随时提交报修</p>
      </div>
      <div class="welcome-art">
        <div class="art-circle c1"></div>
        <div class="art-circle c2"></div>
        <div class="art-circle c3"></div>
      </div>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="6" :xs="12" :sm="12" :md="6" v-for="(s, i) in stats" :key="s.label"
        :class="'animate-in animate-in-delay-' + (i + 1)">
        <div class="stat-card" :class="s.type">
          <div class="stat-header">
            <span class="stat-label">{{ s.label }}</span>
            <div class="stat-icon">
              <el-icon><component :is="s.icon" /></el-icon>
            </div>
          </div>
          <div class="stat-value">{{ s.value }}</div>
          <div class="stat-desc">{{ s.desc }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- 快速操作 -->
    <div class="section-title animate-in animate-in-delay-3">快速操作</div>
    <el-row :gutter="16" class="action-row">
      <el-col :span="6" :xs="12" :sm="12" :md="6" v-for="(a, i) in actions" :key="a.label"
        :class="'animate-in animate-in-delay-' + (i + 3)">
        <div class="action-card" @click="$router.push(a.path)">
          <div class="action-icon" :style="{ background: a.gradient }">
            <el-icon :size="24"><component :is="a.icon" /></el-icon>
          </div>
          <h3>{{ a.label }}</h3>
          <p>{{ a.desc }}</p>
        </div>
      </el-col>
    </el-row>

    <!-- 最近工单 -->
    <div class="section-title animate-in animate-in-delay-4">最近工单</div>
    <div class="content-card animate-in animate-in-delay-4">
      <div class="card-body" style="padding:0">
        <el-table :data="recentTickets" stripe style="width:100%" v-loading="loading">
          <el-table-column label="标题" min-width="200">
            <template #default="{row}">
              <span class="ticket-link" @click="$router.push(`/ticket/detail/${row.id}`)">{{ row.title }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{row}"><TicketStatusTag :status="row.status" /></template>
          </el-table-column>
          <el-table-column label="优先级" width="80">
            <template #default="{row}"><PriorityTag :priority="row.priority" /></template>
          </el-table-column>
          <el-table-column label="创建时间" width="120">
            <template #default="{row}">{{ row.created_at?.slice(0, 10) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="80" fixed="right">
            <template #default="{row}">
              <el-button link type="primary" @click="$router.push(`/ticket/detail/${row.id}`)">查看</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-if="!recentTickets.length && !loading" class="empty-state">
          <div class="empty-icon"><el-icon :size="48"><FolderOpened /></el-icon></div>
          <h3>暂无工单</h3>
          <p>提交您的第一个报修工单，体验 AI 智能诊断</p>
          <el-button type="primary" @click="$router.push('/ticket/submit')">立即报修</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, markRaw } from 'vue'
import { useUserStore } from '@/stores/user'
import { ticketApi, type TicketBrief } from '@/api/ticket'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'
import PriorityTag from '@/components/business/PriorityTag.vue'
import { Tickets, DocumentAdd, Goods, Plus, List, FolderOpened } from '@element-plus/icons-vue'

const userStore = useUserStore()
const recentTickets = ref<TicketBrief[]>([])
const loading = ref(false)

const stats = ref([
  { label: '待处理工单', value: '-', desc: '需要关注', type: 'warning', icon: markRaw(Tickets) },
  { label: '处理中', value: '-', desc: '正在维修', type: 'primary', icon: markRaw(DocumentAdd) },
  { label: '已完成', value: '-', desc: '本月完成', type: 'success', icon: markRaw(Goods) },
])

const actions = [
  { label: '提交报修', desc: 'AI 智能诊断', path: '/ticket/submit', gradient: 'linear-gradient(135deg, #6C5CE7, #A29BFE)', icon: markRaw(Plus) },
  { label: '我的工单', desc: '查看进度', path: '/ticket/list', gradient: 'linear-gradient(135deg, #00B894, #55EFC4)', icon: markRaw(List) },
  { label: '我的订单', desc: '支付管理', path: '/order/list', gradient: 'linear-gradient(135deg, #0984E3, #74B9FF)', icon: markRaw(Goods) },
]

onMounted(async () => {
  loading.value = true
  try {
    const r = await ticketApi.myList({ page: 1, size: 5 })
    recentTickets.value = r.data?.rows || []

    // 计算统计
    const all = await ticketApi.myList({ page: 1, size: 100 })
    const rows = all.data?.rows || []
    stats.value[0].value = String(rows.filter((t: TicketBrief) => ['pending', 'quoting', 'paying'].includes(t.status)).length)
    stats.value[1].value = String(rows.filter((t: TicketBrief) => ['processing'].includes(t.status)).length)
    stats.value[2].value = String(rows.filter((t: TicketBrief) => t.status === 'completed').length)
  } catch {} finally { loading.value = false }
})
</script>

<style scoped>
.home-page {
  max-width: 1200px;
  margin: 0 auto;
}

/* 欢迎横幅 */
.welcome-banner {
  background: var(--gradient-hero);
  border-radius: var(--radius-xl);
  padding: 32px 36px;
  color: #fff;
  position: relative;
  overflow: hidden;
  margin-bottom: 24px;
}

.welcome-content h1 {
  font-size: 24px;
  font-weight: 700;
  margin-bottom: 8px;
}

.welcome-content p {
  font-size: 14px;
  opacity: .85;
}

.welcome-art {
  position: absolute;
  right: 0;
  top: 0;
  bottom: 0;
  width: 300px;
}

.art-circle {
  position: absolute;
  border-radius: 50%;
  background: rgba(255,255,255,.1);
}

.art-circle.c1 { width: 180px; height: 180px; right: -30px; top: -40px; }
.art-circle.c2 { width: 120px; height: 120px; right: 60px; bottom: -30px; }
.art-circle.c3 { width: 80px; height: 80px; right: 160px; top: 20px; }

/* 统计卡片 */
.stat-row { margin-bottom: 24px; }
.stat-row .el-col { margin-bottom: 12px; }

.stat-card {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  padding: 20px;
  box-shadow: var(--shadow-sm);
  transition: var(--transition);
  position: relative;
  overflow: hidden;
}

.stat-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 3px;
}

.stat-card.primary::before { background: var(--gradient-primary); }
.stat-card.success::before { background: var(--gradient-success); }
.stat-card.warning::before { background: var(--gradient-warning); }
.stat-card.info::before { background: var(--gradient-info); }

.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-card-hover);
}

.stat-card .stat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.stat-card .stat-label {
  font-size: 13px;
  color: var(--text-secondary);
  font-weight: 500;
}

.stat-card .stat-icon {
  width: 36px; height: 36px;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
}

.stat-card.primary .stat-icon { background: var(--color-primary-bg); color: var(--color-primary); }
.stat-card.success .stat-icon { background: var(--color-success-bg); color: var(--color-success); }
.stat-card.warning .stat-icon { background: var(--color-warning-bg); color: var(--color-warning-dark); }
.stat-card.info .stat-icon { background: var(--color-info-bg); color: var(--color-info); }

.stat-card .stat-value {
  font-size: 28px;
  font-weight: 800;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}

.stat-card .stat-desc {
  font-size: 12px;
  color: var(--text-hint);
  margin-top: 2px;
}

/* 区块标题 */
.section-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 16px;
}

/* 快速操作 */
.action-row { margin-bottom: 24px; }
.action-row .el-col { margin-bottom: 12px; }

.action-card {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  padding: 24px;
  text-align: center;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
  transition: var(--transition);
  border: 1px solid transparent;
}

.action-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-card-hover);
  border-color: var(--color-primary-light);
}

.action-card .action-icon {
  width: 52px; height: 52px;
  border-radius: var(--radius);
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 12px;
  color: #fff;
}

.action-card h3 {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.action-card p {
  font-size: 12px;
  color: var(--text-secondary);
}

/* 工单链接 */
.ticket-link {
  color: var(--text-primary);
  cursor: pointer;
  font-size: 13px;
  transition: var(--transition-fast);
}

.ticket-link:hover { color: var(--color-primary); }
</style>
