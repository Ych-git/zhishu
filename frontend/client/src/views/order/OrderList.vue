<template>
  <div class="order-list-page">
    <div class="page-header"><div><h2>我的订单</h2><p class="subtitle">查看主订单、追加订单和支付状态</p></div></div>
    <div class="filter-panel">
      <div class="status-filter"><span>订单状态</span><el-radio-group v-model="status" @change="changeFilter"><el-radio-button value="">全部</el-radio-button><el-radio-button value="pending">待支付</el-radio-button><el-radio-button value="paid">已支付</el-radio-button><el-radio-button value="cancelled">已取消</el-radio-button></el-radio-group></div>
      <el-input v-model="search" :prefix-icon="Search" clearable placeholder="搜索订单号" style="width:260px" @input="onSearch" />
    </div>
    <div class="content-card">
      <el-table :data="orders" stripe v-loading="loading">
        <el-table-column prop="order_no" label="订单编号" min-width="210"><template #default="{row}"><div class="order-number"><strong>{{ row.order_no }}</strong><span v-if="row.parent_order_id">追加于 {{ shortId(row.parent_order_id) }}</span></div></template></el-table-column>
        <el-table-column prop="ticket_id" label="关联工单" min-width="150"><template #default="{row}"><el-button link type="primary" @click="$router.push(`/ticket/detail/${row.ticket_id}`)">{{ shortId(row.ticket_id) }}</el-button></template></el-table-column>
        <el-table-column label="类型" width="100"><template #default="{row}"><el-tag :type="row.parent_order_id ? 'success' : 'info'" size="small">{{ row.parent_order_id ? '追加订单' : '主订单' }}</el-tag></template></el-table-column>
        <el-table-column label="总金额" width="130"><template #default="{row}"><AmountDisplay :amount="row.total_amount" show-icon /></template></el-table-column>
        <el-table-column label="状态" width="100"><template #default="{row}"><el-tag :type="tagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag></template></el-table-column>
        <el-table-column label="创建时间" width="170"><template #default="{row}">{{ formatTime(row.created_at) }}</template></el-table-column>
        <el-table-column label="操作" width="120" fixed="right"><template #default="{row}"><el-button v-if="row.status === 'pending'" link type="primary" @click="$router.push(`/payment/${row.id}`)">去支付</el-button><el-button v-else link @click="$router.push(`/order/detail/${row.id}`)">详情</el-button></template></el-table-column>
      </el-table>
      <div v-if="!orders.length && !loading" class="empty-state"><div class="empty-icon"><el-icon><Goods /></el-icon></div><h3>没有符合条件的订单</h3><p>{{ status || search ? '清除筛选条件后查看全部订单' : '确认报价后系统会生成订单' }}</p><el-button v-if="status || search" @click="clearFilters">清除筛选</el-button></div>
      <el-pagination v-if="total > size" v-model:current-page="page" :page-size="size" :total="total" layout="total, prev, pager, next" @current-change="load" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Goods, Search } from '@element-plus/icons-vue'
import { orderApi } from '@/api/order'
import AmountDisplay from '@/components/business/AmountDisplay.vue'

const orders = ref<any[]>([]); const loading = ref(false); const page = ref(1); const size = 20; const total = ref(0); const status = ref(''); const search = ref('')
const STATUS_LABELS: Record<string, string> = { pending: '待支付', paid: '已支付', cancelled: '已取消', completed: '已完成' }
const STATUS_TYPES: Record<string, string> = { pending: 'warning', paid: 'success', cancelled: 'info', completed: 'success' }
const statusLabel = (value: string) => STATUS_LABELS[value] || value
const tagType = (value: string) => STATUS_TYPES[value] || 'info'
const shortId = (value?: string) => value ? `#${value.slice(0, 8)}` : '-'
const formatTime = (value?: string) => value ? value.replace('T', ' ').slice(0, 16) : '-'
let timer: ReturnType<typeof setTimeout>
function onSearch() { clearTimeout(timer); timer = setTimeout(() => { page.value = 1; load() }, 300) }
function changeFilter() { page.value = 1; load() }
function clearFilters() { status.value = ''; search.value = ''; page.value = 1; load() }
onMounted(load)
async function load() { loading.value = true; try { const r = await orderApi.myList({ page: page.value, size, status: status.value || undefined, search: search.value || undefined }); orders.value = r.data?.rows || []; total.value = r.data?.total || 0 } finally { loading.value = false } }
</script>

<style scoped>
.order-list-page { max-width: 1240px; margin: 0 auto; }
.filter-panel { min-height: 72px; margin-bottom: 16px; padding: 14px 18px; display: flex; align-items: center; justify-content: space-between; gap: 16px; border: 1px solid #dbe3ee; background: #fff; }
.status-filter { display: flex; align-items: center; gap: 14px; }.status-filter > span { color: var(--text-secondary); font-size: 13px; }
.order-number { display: flex; flex-direction: column; gap: 2px; }.order-number strong { font-family: var(--font-mono); font-size: 13px; }.order-number span { color: var(--text-secondary); font-size: 11px; }
@media (max-width: 760px) { .filter-panel, .status-filter { align-items: stretch; flex-direction: column; } .filter-panel .el-input { width: 100% !important; } }
</style>
