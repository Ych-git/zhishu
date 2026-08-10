<template>
  <div class="payment-page">
      <el-card class="pay-card">
        <!-- 等待加载 -->
        <div v-if="!order && !error" class="pay-body">
          <el-icon class="is-loading" :size="32"><Loading /></el-icon>
          <p>加载订单信息...</p>
        </div>

        <!-- 支付中 -->
        <template v-else-if="order && !paid && !error">
          <div class="pay-body">
            <h2>确认支付</h2>
            <p class="order-no">订单号：{{ order.order_no }}</p>
            <h1 class="amount">¥{{ (order.total_amount / 100).toFixed(2) }}</h1>

            <el-radio-group v-model="channel" class="channel-select">
              <el-radio-button value="wechat">
                <el-icon><ChatDotRound /></el-icon> 微信支付
              </el-radio-button>
              <el-radio-button value="alipay">
                <el-icon><Money /></el-icon> 支付宝
              </el-radio-button>
            </el-radio-group>

            <el-button type="primary" size="large" :loading="loading" @click="pay" class="pay-btn">
              立即支付
            </el-button>
          </div>
        </template>

        <!-- 支付成功 -->
        <div v-else-if="paid" class="pay-body">
          <el-icon :size="64" color="#52c41a"><CircleCheck /></el-icon>
          <h2 style="color:#52c41a;margin:12px 0">支付成功！</h2>
          <div class="pay-actions">
            <el-button type="primary" @click="$router.push('/ticket/list')">查看工单</el-button>
            <el-button @click="$router.push(`/order/detail/${orderId}`)">查看订单</el-button>
          </div>
        </div>

        <!-- 错误 -->
        <div v-else class="pay-body">
          <el-icon :size="64" color="#ff4d4f"><Close /></el-icon>
          <h2 style="color:#ff4d4f">{{ error }}</h2>
          <el-button type="primary" @click="$router.back()">返回</el-button>
        </div>
      </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Loading, CircleCheck, Close, ChatDotRound, Money } from '@element-plus/icons-vue'
import { orderApi, paymentApi } from '@/api/order'
import httpClient from '@/api/client'

const route = useRoute()
const orderId = route.params.orderId as string
const order = ref<any>(null)
const channel = ref('wechat')
const loading = ref(false)
const paid = ref(false)
const error = ref('')
let pollTimer: ReturnType<typeof setInterval> | null = null

onMounted(async () => {
  try {
    order.value = (await orderApi.detail(orderId)).data
    if (order.value.status === 'paid') paid.value = true
  } catch { error.value = '订单加载失败' }
})

onUnmounted(() => { if (pollTimer) clearInterval(pollTimer) })

async function pay() {
  loading.value = true
  try {
    await paymentApi.create(orderId, channel.value)
    // Mock 模式：create 内部自动回调，稍等即可
    await new Promise(rs => setTimeout(rs, 800))
    const r = await paymentApi.status(orderId)
    if (r.data?.order_status === 'paid') {
      paid.value = true
      ElMessage.success('支付成功')
    } else {
      error.value = '支付未完成，请查看订单状态'
    }
  } catch {
    error.value = '支付失败，请重试'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.payment-page { max-width: 1100px; margin: 0 auto; display: flex; justify-content: center; align-items: center; min-height: calc(100vh - 120px); padding: 24px; }
.pay-card { width: 440px; border-radius: 16px; }
.pay-body { text-align: center; padding: 24px 0; }
.order-no { color: #8c8c8c; font-size: 13px; }
.amount { font-size: 36px; font-weight: 700; color: #6C5CE7; margin: 8px 0 20px; }
.channel-select { margin-bottom: 24px; }
.pay-btn { width: 200px; height: 44px; font-size: 16px; }
.pay-actions { display: flex; gap: 12px; justify-content: center; margin-top: 16px; }
</style>
