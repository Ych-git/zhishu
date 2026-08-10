<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h2>我的报价</h2>
        <p class="subtitle">查看和管理您的报价单</p>
      </div>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.status" placeholder="全部状态" clearable style="width:130px" @change="loadData">
        <el-option v-for="s in statusOptions" :key="s.value" :label="s.label" :value="s.value" />
      </el-select>
      <el-select v-model="filters.type" placeholder="全部类型" clearable style="width:130px" @change="loadData">
        <el-option label="主报价" value="main" />
        <el-option label="追加报价" value="additional" />
      </el-select>
      <el-button type="primary" @click="loadData">查询</el-button>
    </div>

    <div class="content-card">
      <el-table :data="quotations" stripe v-loading="loading" size="small">
        <el-table-column prop="quotation_no" label="报价单号" width="180" />
        <el-table-column label="类型" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.quotation_type === 'additional' ? 'warning' : 'info'">
              {{ row.quotation_type === 'main' ? '主报价' : '追加' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="金额" width="120">
          <template #default="{ row }">
            <AmountDisplay :amount="row.total_amount" show-icon />
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">
            {{ row.created_at?.replace('T', ' ').slice(0, 16) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="$router.push(`/dispatch/ticket/${row.ticket_id}`)">
              查看工单
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-if="total > size"
        v-model:current-page="page"
        :page-size="size"
        :total="total"
        layout="prev, pager, next"
        style="margin-top:16px;justify-content:flex-end"
        @current-change="loadData"
      />

      <div v-if="!quotations.length && !loading" class="empty-state">
        <div class="empty-icon">💰</div>
        <h3>暂无报价</h3>
        <p>当前筛选条件下没有报价单</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { engineerQuotationApi } from '@/api/quotation'
import AmountDisplay from '@/components/business/AmountDisplay.vue'

interface QuotationItem {
  id: string
  quotation_no: string
  quotation_type: string
  ticket_id: string
  service_fee: number
  repair_fee: number
  parts_fee: number
  total_amount: number
  status: string
  created_at: string
}

const quotations = ref<QuotationItem[]>([])
const loading = ref(false)
const page = ref(1)
const size = ref(20)
const total = ref(0)

const filters = reactive({
  status: '' as string,
  type: '' as string,
})

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '待确认', value: 'pending' },
  { label: '待支付', value: 'confirmed' },
  { label: '已确认', value: 'locked' },
  { label: '已驳回', value: 'rejected' },
  { label: '已过期', value: 'expired' },
]

const STATUS_LABELS: Record<string, string> = {
  draft: '草稿', pending: '待确认', confirmed: '待支付',
  locked: '已确认', rejected: '已驳回', expired: '已过期',
}
const STATUS_TYPES: Record<string, string> = {
  confirmed: '', locked: 'success', rejected: 'danger',
  expired: 'warning', pending: 'warning',
}

function statusLabel(s: string) { return STATUS_LABELS[s] || s }
function statusType(s: string) { return STATUS_TYPES[s] || 'info' }

onMounted(loadData)

async function loadData() {
  loading.value = true
  try {
    const params: Record<string, string | number> = { page: page.value, size: size.value }
    const res = await engineerQuotationApi.list(params)
    let rows = res.data?.rows || []

    if (filters.status) {
      rows = rows.filter((q: QuotationItem) => q.status === filters.status)
    }
    if (filters.type) {
      rows = rows.filter((q: QuotationItem) => q.quotation_type === filters.type)
    }

    quotations.value = rows
    total.value = rows.length
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page-container { max-width: 1300px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 16px; }
.page-header h2 { font-size: 20px; font-weight: 700; color: #2d3436; margin: 0; }
.page-header .subtitle { font-size: 13px; color: var(--text-secondary); margin-top: 4px; }
.filter-bar { display: flex; gap: 10px; margin-bottom: 16px; }
</style>
