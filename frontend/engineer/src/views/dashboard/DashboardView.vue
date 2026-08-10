<template>
  <div class="dashboard-page">
    <!-- 欢迎横幅 -->
    <div class="welcome-banner animate-in">
      <div class="welcome-content">
        <h1>工作台</h1>
        <p>欢迎回来，{{ userStore.userInfo?.realName || '工程师' }}，今天有 {{ stats.active }} 个工单等待处理</p>
      </div>
      <div class="welcome-art">
        <div class="art-circle c1"></div>
        <div class="art-circle c2"></div>
      </div>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="6" :xs="12" :sm="6" v-for="(s, i) in statCards" :key="s.label"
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

    <!-- 工单队列 + 快捷操作 -->
    <el-row :gutter="16">
      <el-col :span="16" :xs="24" :md="16">
        <div class="content-card animate-in animate-in-delay-3">
          <div class="card-header">
            <span class="card-title">待处理工单</span>
            <el-button link type="primary" @click="$router.push('/ticket/list')">查看全部</el-button>
          </div>
          <div class="card-body" style="padding:0">
            <el-table
              :data="recentTickets"
              stripe
              size="small"
              style="width:100%"
              @row-click="(row: any) => $router.push(`/ticket/detail/${row.id}`)"
            >
              <el-table-column label="标题" min-width="200">
                <template #default="{row}">
                  <div style="display:flex;align-items:center;gap:8px">
                    <PriorityTag :priority="row.priority" />
                    <span class="ticket-link">{{ row.title }}</span>
                    <el-tag v-if="row.is_locked" type="danger" size="small">锁</el-tag>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="90">
                <template #default="{row}"><TicketStatusTag :status="row.status" /></template>
              </el-table-column>
              <el-table-column label="创建" width="100">
                <template #default="{row}">{{ row.created_at?.slice(0, 10) }}</template>
              </el-table-column>
            </el-table>

            <div v-if="!recentTickets.length" class="empty-state">
              <div class="empty-icon"><el-icon :size="48"><CircleCheckFilled /></el-icon></div>
              <h3>暂无待处理工单</h3>
              <p>所有工单已处理完毕</p>
            </div>
          </div>
        </div>
      </el-col>

      <el-col :span="8" :xs="24" :md="8">
        <div class="content-card animate-in animate-in-delay-4">
          <div class="card-header">
            <span class="card-title">快捷操作</span>
          </div>
          <div class="card-body">
            <div class="quick-actions">
              <div class="quick-action-item" @click="$router.push('/ticket/list')">
                <div class="qa-icon" style="background:var(--color-primary-bg);color:var(--color-primary)">
                  <el-icon><Tickets /></el-icon>
                </div>
                <div class="qa-text">
                  <strong>工单队列</strong>
                  <span>查看所有工单</span>
                </div>
              </div>
              <div class="quick-action-item" @click="$router.push('/knowledge')">
                <div class="qa-icon" style="background:var(--color-success-bg);color:var(--color-success)">
                  <el-icon><Search /></el-icon>
                </div>
                <div class="qa-text">
                  <strong>知识库</strong>
                  <span>检索故障案例</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed, markRaw } from 'vue'
import { useUserStore } from '@/stores/user'
import { Clock, CircleCheck, CircleCheckFilled, Tickets, Search, Document } from '@element-plus/icons-vue'
import { engineerTicketApi } from '@/api/ticket'
import { engineerQuotationApi } from '@/api/quotation'
import PriorityTag from '@/components/business/PriorityTag.vue'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'

const userStore = useUserStore()
const recentTickets = ref<any[]>([])
const stats = reactive({ quoting: 0, active: 0, resolved: 0 })

const statCards = computed(() => [
  { label: '待报价工单', value: String(stats.quoting), desc: stats.quoting ? '请及时提交报价' : '暂无', type: stats.quoting ? 'warning' : 'info', icon: markRaw(Document) },
  { label: '处理中工单', value: String(stats.active), desc: '需要您处理', type: 'warning', icon: markRaw(Clock) },
  { label: '已完成', value: String(stats.resolved), desc: '本月完成', type: 'success', icon: markRaw(CircleCheck) },
])

onMounted(async () => {
  try {
    const [tRes, dRes] = await Promise.all([
      engineerTicketApi.list({ size: 100 }),
      engineerQuotationApi.getDispatches().catch(() => ({ data: [] })),
    ])
    const allRows: any[] = tRes.data?.rows || []
    const dList: any[] = dRes.data || []
    recentTickets.value = allRows.filter((t: any) => ['processing'].includes(t.status)).slice(0, 5)
    stats.quoting = dList.filter((d: any) => d.status === 'pending').length
    stats.active = allRows.filter((t: any) => ['processing'].includes(t.status)).length
    stats.resolved = allRows.filter((t: any) => t.status === 'completed').length
  } catch {}
})
</script>

<style scoped>
.dashboard-page { max-width: 1200px; margin: 0 auto; }

.welcome-banner {
  background: var(--gradient-success);
  border-radius: var(--radius-xl);
  padding: 28px 32px;
  color: #fff;
  position: relative;
  overflow: hidden;
  margin-bottom: 20px;
}

.welcome-content h1 { font-size: 22px; font-weight: 700; margin-bottom: 6px; }
.welcome-content p { font-size: 14px; opacity: .85; }

.welcome-art { position: absolute; right: 0; top: 0; bottom: 0; width: 200px; }
.art-circle { position: absolute; border-radius: 50%; background: rgba(255,255,255,.1); }
.art-circle.c1 { width: 140px; height: 140px; right: -20px; top: -30px; }
.art-circle.c2 { width: 90px; height: 90px; right: 60px; bottom: -20px; }

.stat-row { margin-bottom: 16px; }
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
.stat-card.danger::before { background: var(--gradient-danger); }
.stat-card.info::before { background: var(--gradient-info); }

.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-card-hover);
}

.stat-card .stat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.stat-card .stat-label { font-size: 13px; color: var(--text-secondary); font-weight: 500; }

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
.stat-card.danger .stat-icon { background: var(--color-danger-bg); color: var(--color-danger); }
.stat-card.info .stat-icon { background: var(--color-info-bg); color: var(--color-info); }

.stat-card .stat-value { font-size: 28px; font-weight: 800; color: var(--text-primary); font-variant-numeric: tabular-nums; }
.stat-card .stat-desc { font-size: 12px; color: var(--text-hint); margin-top: 2px; }

.ticket-link { cursor: pointer; color: var(--text-primary); font-size: 13px; }
.ticket-link:hover { color: var(--color-primary); }

.quick-actions { display: flex; flex-direction: column; gap: 8px; }

.quick-action-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border-radius: var(--radius);
  cursor: pointer;
  transition: var(--transition-fast);
}

.quick-action-item:hover { background: var(--bg-page); }

.qa-icon {
  width: 40px; height: 40px;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}

.qa-text { display: flex; flex-direction: column; }
.qa-text strong { font-size: 13px; font-weight: 600; color: var(--text-primary); }
.qa-text span { font-size: 12px; color: var(--text-hint); }
</style>
