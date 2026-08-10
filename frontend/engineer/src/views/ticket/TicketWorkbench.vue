<template>
  <div class="workbench-page">
    <div class="page-header">
      <div>
        <h2>工单工作台</h2>
        <p class="subtitle">管理和处理您的工单</p>
      </div>
      <el-tag v-if="activeCount" type="warning" effect="dark" size="default">{{ activeCount }} 个待处理</el-tag>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="8" :xs="8">
        <div class="stat-card info animate-in animate-in-delay-1">
          <div class="stat-header">
            <span class="stat-label">总工单</span>
            <div class="stat-icon"><el-icon><Tickets /></el-icon></div>
          </div>
          <div class="stat-value">{{ stats.total }}</div>
        </div>
      </el-col>
      <el-col :span="8" :xs="8">
        <div class="stat-card warning animate-in animate-in-delay-2">
          <div class="stat-header">
            <span class="stat-label">待处理</span>
            <div class="stat-icon"><el-icon><Clock /></el-icon></div>
          </div>
          <div class="stat-value">{{ stats.active }}</div>
        </div>
      </el-col>
      <el-col :span="8" :xs="8">
        <div class="stat-card success animate-in animate-in-delay-3">
          <div class="stat-header">
            <span class="stat-label">已解决</span>
            <div class="stat-icon"><el-icon><CircleCheck /></el-icon></div>
          </div>
          <div class="stat-value">{{ stats.resolved }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- 工单表格 -->
    <div class="content-card animate-in animate-in-delay-3">
      <div class="card-body">
        <div class="toolbar">
          <el-input v-model="search" placeholder="搜索工单标题..." :prefix-icon="Search" clearable style="width:240px" @input="onSearch" />
          <el-select v-model="filterStatus" placeholder="全部状态" clearable style="width:140px" @change="onFilter">
            <el-option v-for="s in STATUS_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
          </el-select>
          <el-select v-model="filterPriority" placeholder="全部优先级" clearable style="width:140px" @change="onFilter">
            <el-option label="P1 紧急" value="P1" />
            <el-option label="P2 重要" value="P2" />
            <el-option label="P3 普通" value="P3" />
          </el-select>
        </div>

        <el-table :data="tickets" stripe v-loading="loading" style="margin-top:16px;width:100%">
          <el-table-column type="index" width="50" />
          <el-table-column label="标题" min-width="240">
            <template #default="{row}">
              <div style="display:flex;align-items:center;gap:8px">
                <el-tag v-if="row.is_locked" type="danger" size="small" effect="dark">锁</el-tag>
                <PriorityTag :priority="row.priority" />
                <span class="ticket-link" @click="$router.push(`/ticket/detail/${row.id}`)">{{ row.title }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{row}"><TicketStatusTag :status="row.status" /></template>
          </el-table-column>
          <el-table-column label="创建" width="105">
            <template #default="{row}">{{ row.created_at?.slice(0, 10) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="160" fixed="right">
            <template #default="{row}">
              <el-button link type="primary" @click="$router.push(`/ticket/detail/${row.id}`)">{{ ['completed','cancelled'].includes(row.status) ? '查看' : '处理' }}</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-if="!tickets.length && !loading" class="empty-state">
          <div class="empty-icon"><el-icon :size="48"><Document /></el-icon></div>
          <h3>暂无工单</h3>
          <p>当前筛选条件下没有工单</p>
        </div>
      </div>

      <div v-if="total > pageSize" class="card-body" style="border-top:1px solid rgba(0,0,0,.04);padding:12px 20px">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="load"
          style="justify-content:center"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Tickets, Clock, CircleCheck, Document } from '@element-plus/icons-vue'
import { engineerTicketApi } from '@/api/ticket'
import PriorityTag from '@/components/business/PriorityTag.vue'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'
import httpClient from '@/api/client'

const tickets = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const total = ref(0)
const pageSize = 20

const search = ref('')
const filterStatus = ref('')
const filterPriority = ref('')

const stats = reactive({ total: 0, active: 0, resolved: 0 })
const activeCount = ref(0)

const STATUS_OPTIONS = [
  { label: '处理中', value: 'processing' },
  { label: '待确认', value: 'confirming' }, { label: '已完成', value: 'completed' },
]

let searchTimer: ReturnType<typeof setTimeout>
function onSearch() { clearTimeout(searchTimer); searchTimer = setTimeout(() => { page.value = 1; load() }, 300) }
function onFilter() { page.value = 1; load() }

onMounted(load)
async function load() {
  loading.value = true
  try {
    const r = await engineerTicketApi.list({ page: page.value, size: pageSize })
    const rows = r.data?.rows || []
    let filtered = rows
    if (search.value) {
      const q = search.value.toLowerCase()
      filtered = filtered.filter((t: any) => t.title?.toLowerCase().includes(q))
    }
    if (filterStatus.value) filtered = filtered.filter((t: any) => t.status === filterStatus.value)
    if (filterPriority.value) filtered = filtered.filter((t: any) => t.priority === filterPriority.value)
    tickets.value = filtered
    total.value = filtered.length
    stats.total = rows.length
    stats.active = rows.filter((t: any) => ['processing'].includes(t.status)).length
    stats.resolved = rows.filter((t: any) => t.status === 'completed').length
    activeCount.value = stats.active
  } finally { loading.value = false }
}

async function acceptTicket(id: string) {
  await httpClient.put(`/engineer/tickets/${id}/accept`)
  ElMessage.success('已受理')
  load()
}
</script>

<style scoped>
.workbench-page { max-width: 1200px; margin: 0 auto; }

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

.toolbar { display: flex; gap: 12px; flex-wrap: wrap; }
.ticket-link { cursor: pointer; color: var(--text-primary); font-size: 13px; }
.ticket-link:hover { color: var(--color-primary); }
</style>
