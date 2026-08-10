<template>
  <div class="ticket-mgmt-page">
    <div class="page-header">
      <div>
        <h2>工单管理</h2>
        <p class="subtitle">查看和管理所有工单</p>
      </div>
    </div>

    <div class="content-card">
      <div class="card-body">
        <div class="filter-bar">
          <el-input v-model="search" placeholder="搜索工单..." :prefix-icon="Search" clearable @input="onSearch" />
          <el-select v-model="filterStatus" placeholder="全部状态" clearable @change="onFilter">
            <el-option v-for="s in STATUS_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
          </el-select>
          <el-select v-model="filterPriority" placeholder="全部优先级" clearable @change="onFilter">
            <el-option label="P1 紧急" value="P1" />
            <el-option label="P2 重要" value="P2" />
            <el-option label="P3 普通" value="P3" />
          </el-select>
        </div>

        <el-table :data="tickets" stripe v-loading="loading">
          <el-table-column type="index" width="50" />
          <el-table-column label="标题" min-width="240">
            <template #default="{row}">
              <div style="display:flex;align-items:center;gap:8px">
                <PriorityTag :priority="row.priority" />
                <span class="ticket-link" @click="$router.push(`/ticket/detail/${row.id}`)">{{ row.title }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="客户" width="90">
            <template #default="{row}">{{ row.creator_name || row.creator_id?.slice(0, 8) }}</template>
          </el-table-column>
          <el-table-column label="工程师" width="90">
            <template #default="{row}">{{ row.assignee_name || row.assignee_id?.slice(0, 8) || '—' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="90">
            <template #default="{row}"><TicketStatusTag :status="row.status" /></template>
          </el-table-column>
          <el-table-column label="创建" width="95">
            <template #default="{row}">{{ row.created_at?.slice(0, 10) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="100" fixed="right">
            <template #default="{row}">
              <el-button link type="primary" @click="$router.push(`/ticket/detail/${row.id}`)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-if="!tickets.length && !loading" class="empty-state">
          <div class="empty-icon"><el-icon :size="48"><Document /></el-icon></div>
          <h3>暂无工单</h3>
        </div>
      </div>

      <div v-if="total > pageSize" class="card-body" style="border-top:1px solid rgba(0,0,0,.04);padding:12px 20px">
        <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="total, prev, pager, next" @current-change="load" style="justify-content:center" />
      </div>
    </div>

  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Document } from '@element-plus/icons-vue'
import { adminTicketApi } from '@/api/ticket'
import PriorityTag from '@/components/business/PriorityTag.vue'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'

const tickets = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const total = ref(0)
const pageSize = 20
const search = ref('')
const filterStatus = ref('')
const filterPriority = ref('')

const STATUS_OPTIONS = [
  { label: '待受理', value: 'pending' }, { label: '待报价', value: 'quoting' },
  { label: '已报价', value: 'quoted' },
  { label: '待支付', value: 'paying' },
  { label: '待人工派单', value: 'manual_dispatch' },
  { label: '处理中', value: 'processing' },
  { label: '待确认', value: 'confirming' }, { label: '已完成', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
]

let searchTimer: ReturnType<typeof setTimeout>
function onSearch() { clearTimeout(searchTimer); searchTimer = setTimeout(() => { page.value = 1; load() }, 300) }
function onFilter() { page.value = 1; load() }

onMounted(load)
async function load() {
  loading.value = true
  try {
    const params: Record<string, any> = { page: page.value, size: pageSize }
    if (filterStatus.value) params.status = filterStatus.value
    if (filterPriority.value) params.priority = filterPriority.value
    if (search.value) params.search = search.value
    const r = await adminTicketApi.list(params)
    tickets.value = r.data?.rows || []
    total.value = r.data?.total || 0
  } finally { loading.value = false }
}
</script>

<style scoped>
.ticket-mgmt-page { max-width: 1300px; margin: 0 auto; }
.toolbar { display: flex; gap: 12px; flex-wrap: wrap; }
.ticket-link { cursor: pointer; color: var(--text-primary); font-size: 13px; }
.ticket-link:hover { color: var(--color-primary); }
</style>
