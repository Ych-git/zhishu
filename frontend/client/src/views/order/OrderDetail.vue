<template>
  <div class="order-detail-page">
      <div class="page-header">
        <el-button :icon="ArrowLeft" text @click="$router.back()">返回</el-button>
        <h2>订单详情</h2>
      </div>

      <el-card v-loading="loading" shadow="hover">
        <template v-if="order">
          <el-descriptions :column="2" border>
            <el-descriptions-item label="订单号">{{ order.order_no }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="statusType(order.status)" size="small">{{ statusLabel(order.status) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="金额">
              <AmountDisplay :amount="order.total_amount" show-icon />
            </el-descriptions-item>
            <el-descriptions-item label="支付渠道">{{ order.pay_channel || '—' }}</el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ order.created_at?.replace('T',' ').slice(0,19) }}</el-descriptions-item>
            <el-descriptions-item label="支付时间">{{ order.pay_time?.replace('T',' ').slice(0,19) || '—' }}</el-descriptions-item>
          </el-descriptions>

          <div class="actions" style="margin-top:20px">
            <el-button v-if="order.status==='pending'" type="primary" @click="goPay">
              <el-icon><Money /></el-icon> 去支付
            </el-button>
            <el-button type="primary" plain v-if="order.parent_order_id" @click="$router.push(`/order/detail/${order.parent_order_id}`)">
              查看主订单
            </el-button>
          </div>
        </template>
        <SkeletonCard v-else />
      </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Money } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { orderApi } from '@/api/order'
import AmountDisplay from '@/components/business/AmountDisplay.vue'
import SkeletonCard from '@/components/business/SkeletonCard.vue'

const route = useRoute()
const router = useRouter()
const order = ref<any>(null)
const loading = ref(false)

const STATUS: Record<string, string> = { pending: '待支付', paid: '已支付', cancelled: '已取消' }
const STATUS_TYPE: Record<string, string> = { pending: 'warning', paid: 'success', cancelled: 'info' }
function statusLabel(s: string) { return STATUS[s] || s }
function statusType(s: string) { return STATUS_TYPE[s] || 'info' }

onMounted(async () => {
  loading.value = true
  try { order.value = (await orderApi.detail(route.params.id as string)).data } finally { loading.value = false }
})

function goPay() { router.push(`/payment/${order.value.id}`) }
</script>

<style scoped>
.order-detail-page { max-width: 1100px; margin: 0 auto; padding: 24px; }
.page-header { display: flex; align-items: center; gap: 12px; margin-bottom: 20px; }
.page-header h2 { font-size: 20px; font-weight: 700; color: #2d3436; margin: 0; }
.actions { display: flex; gap: 10px; }
</style>
