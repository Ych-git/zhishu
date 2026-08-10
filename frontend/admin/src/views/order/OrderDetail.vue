<template>
  <div class="order-detail-page">
    <div class="page-header">
      <div>
        <el-button link type="primary" @click="$router.push('/order/list')">
          <el-icon><ArrowLeft /></el-icon> 返回订单列表
        </el-button>
        <h2>订单详情</h2>
        <p class="subtitle">订单号：{{ order?.order_no || '—' }}</p>
      </div>
      <div v-if="order" class="header-actions">
        <el-tag :type="statusType(order.status)" size="large">{{ statusLabel(order.status) }}</el-tag>
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="content-card">
      <div class="card-body" style="text-align:center;padding:60px">
        <el-icon class="is-loading" :size="32"><Loading /></el-icon>
        <p style="margin-top:12px;color:var(--text-hint)">加载中...</p>
      </div>
    </div>

    <!-- Error -->
    <div v-else-if="loadError" class="content-card">
      <div class="card-body empty-state">
        <div class="empty-icon"><el-icon :size="48"><WarningFilled /></el-icon></div>
        <h3>加载失败</h3>
        <p>{{ loadError }}</p>
        <el-button type="primary" @click="loadOrder">重新加载</el-button>
      </div>
    </div>

    <!-- Content -->
    <template v-else-if="order">
      <!-- 订单信息 -->
      <div class="content-card" style="margin-bottom:20px">
        <div class="card-header">
          <span class="card-title">订单信息</span>
        </div>
        <div class="card-body">
          <el-descriptions :column="2" border>
            <el-descriptions-item label="订单号" :span="2">{{ order.order_no }}</el-descriptions-item>
            <el-descriptions-item label="订单金额">
              <AmountDisplay :amount="order.total_amount" show-icon />
            </el-descriptions-item>
            <el-descriptions-item label="支付金额">
              <AmountDisplay :amount="order.pay_amount" show-icon />
            </el-descriptions-item>
            <el-descriptions-item label="支付渠道">{{ order.pay_channel || '—' }}</el-descriptions-item>
            <el-descriptions-item label="支付流水号">{{ order.pay_transaction_id || '—' }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="statusType(order.status)" size="small">{{ statusLabel(order.status) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="创建时间">
              {{ order.created_at?.replace('T', ' ').slice(0, 19) }}
            </el-descriptions-item>
            <el-descriptions-item label="支付时间">
              {{ order.paid_at?.replace('T', ' ').slice(0, 19) || '—' }}
            </el-descriptions-item>
            <el-descriptions-item label="关联工单" :span="2">
              <el-button
                v-if="order.ticket_id"
                link
                type="primary"
                size="small"
                @click="$router.push(`/ticket/detail/${order.ticket_id}`)"
              >
                {{ order.ticket_id }}（查看工单详情）
              </el-button>
              <span v-else>—</span>
            </el-descriptions-item>
          </el-descriptions>
        </div>
      </div>

      <!-- 支付记录 -->
      <div class="content-card" style="margin-bottom:20px">
        <div class="card-header">
          <span class="card-title">支付记录</span>
        </div>
        <div class="card-body">
          <el-table v-if="payments.length" :data="payments" stripe size="small">
            <el-table-column prop="pay_transaction_id" label="流水号" width="220" />
            <el-table-column label="金额" width="120">
              <template #default="{ row }"><AmountDisplay :amount="row.amount" show-icon /></template>
            </el-table-column>
            <el-table-column prop="pay_channel" label="渠道" width="100" />
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 'success' ? 'success' : 'info'">
                  {{ row.status === 'success' ? '成功' : row.status }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="时间" width="170">
              <template #default="{ row }">{{ row.created_at?.replace('T', ' ').slice(0, 19) }}</template>
            </el-table-column>
          </el-table>
          <div v-else class="empty-state" style="padding:24px">
            <p class="text-hint">暂无支付记录</p>
          </div>
        </div>
      </div>

      <!-- 子订单 -->
      <div class="content-card">
        <div class="card-header">
          <span class="card-title">子订单 ({{ subOrders.length }})</span>
        </div>
        <div class="card-body">
          <el-table v-if="subOrders.length" :data="subOrders" stripe size="small">
            <el-table-column prop="order_no" label="订单号" width="200" />
            <el-table-column label="金额" width="120">
              <template #default="{ row }"><AmountDisplay :amount="row.total_amount" show-icon /></template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="创建时间" width="170">
              <template #default="{ row }">{{ row.created_at?.replace('T', ' ').slice(0, 19) }}</template>
            </el-table-column>
          </el-table>
          <div v-else class="empty-state" style="padding:24px">
            <p class="text-hint">无子订单</p>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, Loading, WarningFilled } from '@element-plus/icons-vue'
import { adminOrderApi } from '@/api/order'
import AmountDisplay from '@/components/business/AmountDisplay.vue'

const route = useRoute()
const orderId = route.params.id as string

const order = ref<any>(null)
const payments = ref<any[]>([])
const subOrders = ref<any[]>([])
const loading = ref(false)
const loadError = ref('')

const ORDER_STATUS_LABELS: Record<string, string> = {
  pending: '待支付', paid: '已支付', cancelled: '已取消',
}
const ORDER_STATUS_TYPES: Record<string, string> = {
  pending: 'warning', paid: 'success', cancelled: 'info',
}

function statusLabel(s: string) { return ORDER_STATUS_LABELS[s] || s }
function statusType(s: string) { return ORDER_STATUS_TYPES[s] || 'info' }

onMounted(loadOrder)

async function loadOrder() {
  loading.value = true
  loadError.value = ''
  try {
    const res = await adminOrderApi.detail(orderId)
    order.value = res.data

    // Load payments from order data if available
    payments.value = order.value?.payments || []

    // Load sub-orders
    try {
      const subRes = await adminOrderApi.subOrders(orderId)
      subOrders.value = Array.isArray(subRes.data) ? subRes.data : []
    } catch {
      subOrders.value = []
    }
  } catch (e: unknown) {
    loadError.value = e instanceof Error ? e.message : '加载订单详情失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.order-detail-page { max-width: 1100px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 22px; font-weight: 700; color: var(--text-primary); margin: 8px 0 4px; }
.page-header .subtitle { font-size: 13px; color: var(--text-secondary); margin: 0; }
.header-actions { display: flex; align-items: center; gap: 8px; }
</style>
