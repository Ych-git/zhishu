<template>
  <div class="order-list-page">
    <div class="page-header">
      <div>
        <h2>我的订单</h2>
        <p class="subtitle">查看和管理您的服务订单</p>
      </div>
    </div>

    <div class="content-card">
      <div class="card-body" style="padding:0">
        <el-table :data="orders" stripe v-loading="loading" style="width:100%">
          <el-table-column prop="order_no" label="订单号" width="200" />
          <el-table-column label="金额" width="140">
            <template #default="{row}"><AmountDisplay :amount="row.total_amount" show-icon /></template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{row}">
              <el-tag :type="tagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="170">
            <template #default="{row}">{{ row.created_at?.replace('T', ' ').slice(0, 16) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="180" fixed="right">
            <template #default="{row}">
              <el-button link type="primary" @click="$router.push(`/order/detail/${row.id}`)">详情</el-button>
              <el-button v-if="row.status === 'pending'" link type="primary" @click="$router.push(`/payment/${row.id}`)">支付</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-if="!orders.length && !loading" class="empty-state">
          <div class="empty-icon">📦</div>
          <h3>暂无订单</h3>
          <p>完成工单报价后将自动生成订单</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { orderApi } from '@/api/order'
import AmountDisplay from '@/components/business/AmountDisplay.vue'

const orders = ref<any[]>([])
const loading = ref(false)

const STATUS_LABELS: Record<string, string> = { pending: '待支付', paid: '已支付', cancelled: '已取消', completed: '已完成' }
const STATUS_TYPES: Record<string, string> = { pending: 'warning', paid: 'success', cancelled: 'info', completed: 'success' }
function statusLabel(s: string) { return STATUS_LABELS[s] || s }
function tagType(s: string) { return STATUS_TYPES[s] || 'info' }

onMounted(async () => {
  loading.value = true
  try { orders.value = (await orderApi.myList({})).data?.rows || [] } finally { loading.value = false }
})
</script>

<style scoped>
.order-list-page { max-width: 1200px; margin: 0 auto; }
</style>
