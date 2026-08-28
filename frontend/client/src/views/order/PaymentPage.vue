<template>
  <div class="payment-page">
    <section class="payment-shell" v-loading="loadingOrder">
      <template v-if="order">
        <header class="payment-header"><div><span>订单支付</span><strong>{{ order.order_no }}</strong></div><el-tag :type="order.status === 'paid' ? 'success' : 'warning'">{{ order.status === 'paid' ? '已支付' : '待支付' }}</el-tag></header>
        <div v-if="state === 'ready' || state === 'creating'" class="payment-body">
          <span class="amount-label">应付金额</span><h1>¥{{ (order.total_amount / 100).toFixed(2) }}</h1>
          <div class="channel-section"><span>支付方式</span><el-radio-group v-model="channel"><el-radio-button value="wechat"><el-icon><ChatDotRound /></el-icon> 微信支付</el-radio-button><el-radio-button value="alipay"><el-icon><Money /></el-icon> 支付宝</el-radio-button></el-radio-group></div>
          <el-button type="primary" size="large" :loading="state === 'creating'" class="primary-action" @click="pay">确认支付</el-button>
        </div>
        <div v-else-if="state === 'waiting'" class="result-body waiting"><div class="result-icon"><el-icon class="is-loading"><Loading /></el-icon></div><h2>等待支付结果</h2><p>支付完成后页面会自动更新，请勿重复发起。</p><div class="result-actions"><el-button :loading="checking" @click="checkStatus">我已完成支付，刷新结果</el-button><el-button link @click="$router.push(`/order/detail/${orderId}`)">稍后查看订单</el-button></div></div>
        <div v-else-if="state === 'paid'" class="result-body success"><div class="result-icon"><el-icon><CircleCheck /></el-icon></div><h2>支付成功</h2><p>订单 {{ order.order_no }} 已完成支付。</p><div class="result-actions"><el-button type="primary" @click="$router.push('/ticket/list')">查看工单</el-button><el-button @click="$router.push(`/order/detail/${orderId}`)">查看订单</el-button></div></div>
        <div v-else class="result-body failed"><div class="result-icon"><el-icon><Warning /></el-icon></div><h2>{{ errorTitle }}</h2><p>{{ errorMessage }}</p><div class="result-actions"><el-button type="primary" @click="resetPayment">重新支付</el-button><el-button :loading="checking" @click="checkStatus">刷新订单状态</el-button></div></div>
      </template>
      <div v-else-if="loadError" class="result-body failed"><div class="result-icon"><el-icon><Warning /></el-icon></div><h2>订单加载失败</h2><p>{{ loadError }}</p><el-button @click="loadOrder">重新加载</el-button></div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ChatDotRound, CircleCheck, Loading, Money, Warning } from '@element-plus/icons-vue'
import { orderApi, paymentApi } from '@/api/order'

const route = useRoute(); const orderId = route.params.orderId as string
const order = ref<any>(null); const channel = ref('wechat'); const state = ref<'ready'|'creating'|'waiting'|'paid'|'failed'>('ready')
const loadingOrder = ref(false); const checking = ref(false); const loadError = ref(''); const errorTitle = ref('支付未完成'); const errorMessage = ref('暂未查询到支付结果。')
let pollTimer: ReturnType<typeof setInterval> | null = null; let pollCount = 0

onMounted(loadOrder); onUnmounted(stopPoll)
async function loadOrder() {
  loadingOrder.value = true; loadError.value = ''
  try { order.value = (await orderApi.detail(orderId)).data; state.value = order.value.status === 'paid' ? 'paid' : order.value.status === 'cancelled' ? 'failed' : 'ready'; if (order.value.status === 'cancelled') { errorTitle.value = '订单已取消'; errorMessage.value = '该订单不能继续支付。' } }
  catch { loadError.value = '无法读取订单信息，请检查网络后重试。' } finally { loadingOrder.value = false }
}
async function pay() {
  state.value = 'creating'
  try { await paymentApi.create(orderId, channel.value); state.value = 'waiting'; startPoll() }
  catch { state.value = 'failed'; errorTitle.value = '支付创建失败'; errorMessage.value = '支付请求未成功创建，可以重新发起。' }
}
function startPoll() { stopPoll(); pollCount = 0; checkStatus(); pollTimer = setInterval(async () => { pollCount += 1; await checkStatus(); if (pollCount >= 30 && state.value === 'waiting') { stopPoll(); state.value = 'failed'; errorTitle.value = '支付结果确认超时'; errorMessage.value = '暂未获取到支付结果，可刷新状态或重新支付。' } }, 2000) }
function stopPoll() { if (pollTimer) clearInterval(pollTimer); pollTimer = null }
async function checkStatus() {
  checking.value = true
  try { const r = await paymentApi.status(orderId); const status = r.data?.order_status; if (status === 'paid') { state.value = 'paid'; order.value.status = 'paid'; stopPoll() } else if (status === 'cancelled') { state.value = 'failed'; errorTitle.value = '订单已取消'; errorMessage.value = '该订单不能继续支付。'; stopPoll() } }
  catch { if (state.value !== 'waiting') { errorTitle.value = '状态查询失败'; errorMessage.value = '暂时无法读取支付状态，请稍后重试。' } } finally { checking.value = false }
}
function resetPayment() { stopPoll(); errorTitle.value = '支付未完成'; errorMessage.value = '暂未查询到支付结果。'; state.value = 'ready' }
</script>

<style scoped>
.payment-page { min-height: calc(100vh - 112px); display: flex; align-items: flex-start; justify-content: center; padding-top: 44px; }
.payment-shell { width: min(560px, 100%); min-height: 440px; border: 1px solid #dbe3ee; background: #fff; }
.payment-header { height: 74px; display: flex; align-items: center; justify-content: space-between; padding: 0 24px; border-bottom: 1px solid #e2e8f0; }
.payment-header div { display: flex; flex-direction: column; }.payment-header span { color: var(--text-secondary); font-size: 12px; }.payment-header strong { font-family: var(--font-mono); font-size: 14px; }
.payment-body { padding: 40px 44px; text-align: center; }.amount-label { color: var(--text-secondary); font-size: 13px; }.payment-body h1 { margin: 6px 0 30px; font-size: 38px; font-variant-numeric: tabular-nums; }
.channel-section { display: flex; flex-direction: column; align-items: stretch; gap: 10px; text-align: left; }.channel-section > span { font-size: 13px; font-weight: 600; }.channel-section .el-radio-group { display: grid; grid-template-columns: 1fr 1fr; }
.primary-action { width: 100%; margin-top: 30px; }
.result-body { min-height: 360px; padding: 54px 36px; display: flex; flex-direction: column; align-items: center; text-align: center; }.result-icon { width: 62px; height: 62px; display: flex; align-items: center; justify-content: center; border-radius: 50%; font-size: 32px; }.waiting .result-icon { background: var(--color-primary-bg); color: var(--color-primary); }.success .result-icon { background: var(--color-success-bg); color: var(--color-success); }.failed .result-icon { background: var(--color-danger-bg); color: var(--color-danger); }
.result-body h2 { margin: 18px 0 6px; font-size: 20px; }.result-body p { max-width: 380px; margin: 0; color: var(--text-secondary); font-size: 13px; }.result-actions { display: flex; justify-content: center; gap: 10px; margin-top: 28px; }
</style>
