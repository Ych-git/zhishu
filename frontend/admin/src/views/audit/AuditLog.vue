<template>
  <div class="page-container">
    <div class="page-header"><h2>操作日志</h2></div>

    <div class="filter-bar">
      <el-select v-model="filters.target_type" placeholder="目标类型" clearable style="width:140px">
        <el-option label="工单" value="ticket" /><el-option label="订单" value="order" /><el-option label="报价" value="quotation" />
        <el-option label="用户" value="user" /><el-option label="知识库" value="knowledge" />
      </el-select>
      <el-input v-model="filters.action" placeholder="操作类型" clearable style="width:140px" />
      <el-date-picker v-model="dateRange" type="daterange" range-separator="至" start-placeholder="开始" end-placeholder="结束" value-format="YYYY-MM-DD" style="width:260px" />
      <el-button type="primary" @click="loadData">查询</el-button>
    </div>

    <div class="content-card">
      <el-table :data="logs" stripe v-loading="loading" size="small">
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{row}">{{ row.created_at?.replace('T',' ').slice(0,19) }}</template>
        </el-table-column>
        <el-table-column prop="operator_name" label="操作人" width="120">
          <template #default="{row}">{{ row.operator_name || row.operator_id?.slice(0,8) || '系统' }}</template>
        </el-table-column>
        <el-table-column prop="action" label="操作" width="120" />
        <el-table-column prop="target_type" label="目标类型" width="100">
          <template #default="{row}"><el-tag size="small">{{ targetLabel(row.target_type) }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="target_id" label="目标ID" width="120">
          <template #default="{row}">{{ row.target_id?.slice(0,8) || '—' }}</template>
        </el-table-column>
        <el-table-column label="详情" min-width="200">
          <template #default="{row}"><code class="detail-code">{{ JSON.stringify(row.detail) }}</code></template>
        </el-table-column>
        <el-table-column prop="ip" label="IP" width="130" />
      </el-table>
      <el-pagination v-if="total>size" v-model:current-page="page" :page-size="size" :total="total" layout="prev, pager, next" style="margin-top:16px;justify-content:flex-end" @current-change="loadData" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { auditApi } from '@/api/audit'

interface AuditLogEntry {
  id: string; created_at: string; operator_name?: string; operator_id?: string
  action: string; target_type: string; target_id?: string; detail?: Record<string, unknown>; ip?: string
}

const logs = ref<AuditLogEntry[]>([])
const loading = ref(false)
const page = ref(1); const size = ref(20); const total = ref(0)
const filters = reactive({ target_type: '', action: '' })
const dateRange = ref<[string, string] | null>(null)

const TARGETS: Record<string,string> = { ticket:'工单', order:'订单', quotation:'报价', user:'用户', knowledge:'知识库', knowledge_article:'文章', knowledge_category:'分类', system_config:'配置' }
function targetLabel(t: string) { return TARGETS[t] || t }

onMounted(loadData)

async function loadData() {
  loading.value = true
  try {
    const params: any = { page: page.value, size: size.value }
    if (filters.target_type) params.target_type = filters.target_type
    if (filters.action) params.action = filters.action
    if (dateRange.value) { params.start_date = dateRange.value[0]; params.end_date = dateRange.value[1] }
    const res = await auditApi.list(params)
    logs.value = res.data?.rows || []
    total.value = res.data?.total || 0
  } finally { loading.value = false }
}
</script>

<style scoped>
.page-container { max-width: 1400px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 16px; }
.page-header h2 { font-size: 20px; font-weight: 700; color: #2d3436; margin: 0; }
.filter-bar { display: flex; gap: 10px; margin-bottom: 16px; align-items: center; flex-wrap: wrap; }
.detail-code { font-size: 12px; background: #f5f5f5; padding: 2px 6px; border-radius: 3px; word-break: break-all; max-height: 60px; overflow-y: auto; display: block; }
</style>
