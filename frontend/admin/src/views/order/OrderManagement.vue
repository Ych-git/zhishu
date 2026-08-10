<template>
  <div class="order-mgmt-page">
    <div class="page-header">
      <div>
        <h2>订单管理</h2>
        <p class="subtitle">查看和管理所有服务订单</p>
      </div>
    </div>

    <div class="content-card">
      <div class="card-body">
        <div class="filter-bar">
          <el-input v-model="search" placeholder="搜索订单号..." :prefix-icon="Search" clearable @input="onSearch" />
          <el-select v-model="filterStatus" placeholder="全部状态" clearable @change="onFilter">
            <el-option label="待支付" value="pending" />
            <el-option label="已支付" value="paid" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </div>

        <el-table :data="orders" stripe v-loading="loading" highlight-current-row @row-click="showDetail">
          <el-table-column prop="order_no" label="订单号" width="190" />
          <el-table-column label="金额" width="120">
            <template #default="{row}"><AmountDisplay :amount="row.total_amount" show-icon /></template>
          </el-table-column>
          <el-table-column label="客户" width="90">
            <template #default="{row}">{{ row.customer_name || row.customer_id?.slice(0, 8) }}</template>
          </el-table-column>
          <el-table-column label="关联工单" min-width="160">
            <template #default="{row}">
              <el-button v-if="row.ticket_id" link type="primary" size="small" @click.stop="$router.push(`/ticket/detail/${row.ticket_id}`)">
                {{ row.ticket_title || '#' + row.ticket_id?.slice(0, 8) }}
              </el-button>
              <span v-else class="text-hint">—</span>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="80">
            <template #default="{row}">
              <el-tag :type="row.quotation_type==='additional'?'info':''" size="small">{{ row.quotation_type==='additional'?'追加':'主报价' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="90">
            <template #default="{row}">
              <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="支付渠道" width="90">
            <template #default="{row}">{{ row.pay_channel || '—' }}</template>
          </el-table-column>
          <el-table-column label="支付时间" width="160">
            <template #default="{row}">{{ formatTime(row.pay_time) }}</template>
          </el-table-column>
          <el-table-column label="创建时间" width="160">
            <template #default="{row}">{{ formatTime(row.created_at) }}</template>
          </el-table-column>
        </el-table>

        <div v-if="!orders.length && !loading" class="empty-state">
          <div class="empty-icon">📦</div>
          <h3>暂无订单</h3>
        </div>
      </div>

      <div v-if="total > pageSize" class="card-body pagination-bar">
        <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="total, prev, pager, next" @current-change="load" style="justify-content:center" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Search } from '@element-plus/icons-vue'
import { adminOrderApi } from '@/api/order'
import AmountDisplay from '@/components/business/AmountDisplay.vue'

const router = useRouter()
const orders = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const total = ref(0)
const pageSize = 20
const search = ref('')
const filterStatus = ref('')

const STATUS_LABELS: Record<string, string> = { pending: '待支付', paid: '已支付', cancelled: '已取消', completed: '已完成' }
const STATUS_TYPES: Record<string, string> = { pending: 'warning', paid: 'success', cancelled: 'info', completed: '' }
function statusLabel(s: string) { return STATUS_LABELS[s] || s }
function statusType(s: string) { return STATUS_TYPES[s] || 'info' }
function formatTime(t: string | null) { return t?.replace('T', ' ').slice(0, 16) || '—' }
function onFilter() { page.value = 1; load() }
let searchTimer: ReturnType<typeof setTimeout>
function onSearch() { clearTimeout(searchTimer); searchTimer = setTimeout(() => { page.value = 1; load() }, 300) }

onMounted(load)
async function load() {
  loading.value = true
  try {
    const r = await adminOrderApi.list({
      page: page.value, size: pageSize,
      status: filterStatus.value || undefined,
      search: search.value || undefined,
    })
    orders.value = r.data?.rows || []
    total.value = r.data?.total || 0
  } finally { loading.value = false }
}

function showDetail(row: any) {
  if (row.ticket_id) router.push(`/ticket/detail/${row.ticket_id}`)
}
</script>

<style scoped>
.order-mgmt-page { max-width: 1400px; margin: 0 auto; }
.toolbar { display: flex; gap: 12px; flex-wrap: wrap; }
.pagination-bar { border-top: 1px solid rgba(0,0,0,.04); padding: 12px 20px; }
.text-hint { color: var(--text-secondary); font-size: 13px; }
</style>
