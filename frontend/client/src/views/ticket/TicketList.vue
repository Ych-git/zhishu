<template>
  <div class="ticket-list-page">
    <div class="page-header">
      <div>
        <h2>我的工单</h2>
        <p class="subtitle">查看和管理您的所有报修工单</p>
      </div>
      <el-button type="primary" @click="$router.push('/ticket/submit')">
        <el-icon><Plus /></el-icon> 提交新工单
      </el-button>
    </div>

    <!-- 筛选栏 -->
    <div class="content-card" style="margin-bottom:16px">
      <div class="card-body">
        <div class="toolbar">
          <el-input
            v-model="search"
            placeholder="搜索工单标题..."
            :prefix-icon="Search"
            clearable
            style="width:280px"
            @input="onSearch"
          />
          <el-select v-model="filterStatus" placeholder="全部状态" clearable style="width:160px" @change="onFilter">
            <el-option v-for="s in STATUS_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
          </el-select>
        </div>
      </div>
    </div>

    <!-- 工单列表 -->
    <div class="content-card">
      <div class="card-body" style="padding:0">
        <el-table :data="tickets" stripe v-loading="loading" style="width:100%">
          <el-table-column label="标题" min-width="240">
            <template #default="{row}">
              <div class="ticket-row">
                <PriorityTag :priority="row.priority" />
                <span class="ticket-link" @click="$router.push(`/ticket/detail/${row.id}`)">{{ row.title }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="分类" width="100">
            <template #default="{row}">{{ row.category || '—' }}</template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{row}"><TicketStatusTag :status="row.status" /></template>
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

        <div v-if="!tickets.length && !loading" class="empty-state">
          <div class="empty-icon"><el-icon :size="48"><Document /></el-icon></div>
          <h3>暂无工单</h3>
          <p>去提交一个报修工单吧</p>
          <el-button type="primary" @click="$router.push('/ticket/submit')">提交报修</el-button>
        </div>
      </div>

      <div v-if="total > 20" class="card-body" style="border-top:1px solid rgba(0,0,0,.04);padding:12px 20px">
        <el-pagination
          v-model:current-page="page"
          :page-size="20"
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
import { ref, onMounted } from 'vue'
import { Plus, Search, Document } from '@element-plus/icons-vue'
import { ticketApi, type TicketBrief } from '@/api/ticket'
import PriorityTag from '@/components/business/PriorityTag.vue'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'

const tickets = ref<TicketBrief[]>([])
const loading = ref(false)
const page = ref(1)
const total = ref(0)
const search = ref('')
const filterStatus = ref('')

const STATUS_OPTIONS = [
  { label: '待受理', value: 'pending' }, { label: '待报价', value: 'quoting' },
  { label: '已报价', value: 'quoted' },
  { label: '待支付', value: 'paying' },
  { label: '待人工派单', value: 'manual_dispatch' }, { label: '处理中', value: 'processing' },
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
    const r = await ticketApi.myList({ page: page.value, size: 20 })
    const rows = r.data?.rows || []
    let filtered = rows
    if (search.value) {
      const q = search.value.toLowerCase()
      filtered = filtered.filter((t: TicketBrief) => t.title?.toLowerCase().includes(q))
    }
    if (filterStatus.value) filtered = filtered.filter((t: TicketBrief) => t.status === filterStatus.value)
    tickets.value = filtered
    total.value = filtered.length
  } finally { loading.value = false }
}
</script>

<style scoped>
.ticket-list-page { max-width: 1200px; margin: 0 auto; }
.toolbar { display: flex; gap: 12px; flex-wrap: wrap; }
.ticket-row { display: flex; align-items: center; gap: 8px; }
.ticket-link { cursor: pointer; color: var(--text-primary); font-size: 13px; transition: var(--transition-fast); }
.ticket-link:hover { color: var(--color-primary); }
</style>
