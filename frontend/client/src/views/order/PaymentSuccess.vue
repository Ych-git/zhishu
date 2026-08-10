<template>
  <div class="payment-success-page">
    <div class="page-header">
      <h2>支付结果</h2>
    </div>

    <el-card shadow="hover" class="result-card">
      <!-- 加载中 -->
      <div v-if="loading" class="result-body">
        <el-icon class="is-loading" :size="48"><Loading /></el-icon>
        <p>正在查询支付结果...</p>
      </div>

      <!-- 错误 -->
      <div v-else-if="error" class="result-body">
        <el-icon :size="72" color="#ff4d4f"><CircleClose /></el-icon>
        <h2 style="color:#ff4d4f;margin:16px 0 8px">{{ error }}</h2>
        <p class="hint">请手动查看订单状态或联系客服</p>
        <div class="result-actions">
          <el-button type="primary" @click="$router.push('/order/list')">查看订单列表</el-button>
          <el-button @click="$router.push('/')">返回首页</el-button>
        </div>
      </div>

      <!-- 支付成功 -->
      <div v-else-if="orderStatus === 'paid'" class="result-body">
        <el-icon :size="72" color="#52c41a"><CircleCheck /></el-icon>
        <h2 style="color:#52c41a;margin:16px 0 8px">支付成功</h2>
        <p class="hint">您的订单已支付成功，工程师将尽快为您服务</p>
        <div v-if="orderInfo" class="order-info">
          <div class="info-item">
            <span class="info-label">订单编号</span>
            <span class="info-value">{{ orderInfo.order_no }}</span>
          </div>
          <div class="info-item">
            <span class="info-label">支付金额</span>
            <span class="info-value"><AmountDisplay :amount="orderInfo.total_amount" show-icon /></span>
          </div>
        </div>
        <div class="result-actions">
          <el-button type="primary" @click="$router.push('/ticket/list')">查看工单</el-button>
          <el-button @click="$router.push(`/order/detail/${orderId}`)">订单详情</el-button>
        </div>
      </div>

      <!-- 未支付 -->
      <div v-else class="result-body">
        <el-icon :size="72" color="#faad14"><Warning /></el-icon>
        <h2 style="color:#faad14;margin:16px 0 8px">{{ statusLabel }}</h2>
        <p class="hint">订单状态：{{ orderStatus || '未知' }}</p>
        <div class="result-actions">
          <el-button type="primary" @click="$router.push(`/payment/${orderId}`)">前往支付</el-button>
          <el-button @click="$router.push('/order/list')">查看订单列表</el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Loading, CircleCheck, CircleClose, Warning } from '@element-plus/icons-vue'
import { paymentApi, orderApi } from '@/api/order'
import AmountDisplay from '@/components/business/AmountDisplay.vue'

interface OrderBrief {
  order_no: string
  total_amount: number
  status: string
}

const route = useRoute()
const orderId = (route.query.order_id as string) || ''
const loading = ref(true)
const error = ref('')
const orderStatus = ref('')
const orderInfo = ref<OrderBrief | null>(null)

const STATUS_LABELS: Record<string, string> = {
  pending: '订单待支付',
  cancelled: '订单已取消',
}

const statusLabel = computed(() => STATUS_LABELS[orderStatus.value] || '订单尚未支付')

onMounted(async () => {
  if (!orderId) {
    error.value = '缺少订单号参数'
    loading.value = false
    return
  }
  try {
    const r = await paymentApi.status(orderId)
    orderStatus.value = r.data?.order_status || ''
    // 尝试获取订单详情
    try {
      const orderR = await orderApi.detail(orderId)
      orderInfo.value = orderR.data
    } catch {
      // 订单详情获取失败不影响支付结果显示
    }
  } catch {
    error.value = '查询支付状态失败，请稍后重试'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.payment-success-page {
  max-width: 1100px;
  margin: 0 auto;
  padding: 24px;
}

.page-header {
  margin-bottom: 24px;
}

.page-header h2 {
  font-size: 20px;
  font-weight: 700;
  color: #2d3436;
  margin: 0;
}

.result-card {
  max-width: 520px;
  margin: 0 auto;
  border-radius: 16px;
}

.result-body {
  text-align: center;
  padding: 32px 16px;
}

.result-body .hint {
  color: #8c8c8c;
  font-size: 14px;
  margin: 8px 0 20px;
}

.order-info {
  margin: 20px auto;
  max-width: 320px;
  background: var(--bg-page, #f8f9fa);
  border-radius: 8px;
  padding: 16px;
  text-align: left;
}

.info-item {
  display: flex;
  justify-content: space-between;
  padding: 6px 0;
  font-size: 14px;
}

.info-label {
  color: #8c8c8c;
}

.info-value {
  color: #2d3436;
  font-weight: 500;
}

.result-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
  margin-top: 8px;
}
</style>
