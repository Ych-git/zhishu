<template>
  <div class="home-page">
    <div class="page-header">
      <div>
        <h2>{{ greeting }}，{{ userStore.userInfo?.realName || '客户' }}</h2>
        <p class="subtitle">优先处理需要您确认的报价、支付和验收事项</p>
      </div>
    </div>

    <div class="metric-grid" v-loading="loading">
      <button v-for="item in metrics" :key="item.label" class="metric" type="button" @click="item.onClick">
        <span class="metric-label">{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
        <el-icon><component :is="item.icon" /></el-icon>
      </button>
    </div>

    <div class="workspace-grid">
      <section class="panel todo-panel">
        <div class="panel-header">
          <div><h3>待我处理</h3><span>{{ todos.length }} 项需要操作</span></div>
        </div>
        <div v-if="todos.length" class="todo-list">
          <article v-for="todo in todos" :key="todo.key" class="todo-item">
            <div class="todo-main">
              <el-tag :type="todo.tagType" size="small">{{ todo.statusText }}</el-tag>
              <strong>{{ todo.title }}</strong>
              <span>{{ todo.meta }}</span>
            </div>
            <el-button :type="todo.primary ? 'primary' : 'default'" @click="todo.action">{{ todo.actionText }}</el-button>
          </article>
        </div>
        <div v-else-if="!loading" class="quiet-empty">
          <el-icon><CircleCheck /></el-icon>
          <div><strong>当前没有待办</strong><span>新的报价、支付或验收事项会出现在这里</span></div>
        </div>
      </section>

      <section class="panel recent-panel">
        <div class="panel-header">
          <div><h3>最近工单</h3><span>跟踪最新服务进度</span></div>
          <el-button link type="primary" @click="router.push('/ticket/list')">查看全部 <el-icon><ArrowRight /></el-icon></el-button>
        </div>
        <el-table :data="recentTickets" v-loading="loading" :show-header="true">
          <el-table-column prop="title" label="服务内容" min-width="210"><template #default="{row}"><button class="link-button" @click="router.push(`/ticket/detail/${row.id}`)">{{ row.title }}</button></template></el-table-column>
          <el-table-column label="状态" width="110"><template #default="{row}"><TicketStatusTag :status="row.status" /></template></el-table-column>
          <el-table-column label="更新时间" width="110"><template #default="{row}">{{ formatDate(row.created_at) }}</template></el-table-column>
        </el-table>
        <div v-if="!recentTickets.length && !loading" class="quiet-empty compact">
          <el-icon><Tickets /></el-icon>
          <div><strong>还没有工单</strong><span>提交报修后可在这里跟踪进度</span></div>
          <el-button type="primary" @click="router.push('/ticket/submit')">提交报修</el-button>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, markRaw, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, CircleCheck, Clock, Goods, Tickets } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { ticketApi, type TicketBrief } from '@/api/ticket'
import { orderApi } from '@/api/order'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'

const router = useRouter()
const userStore = useUserStore()
const tickets = ref<TicketBrief[]>([])
const pendingOrders = ref<any[]>([])
const loading = ref(false)
const greeting = computed(() => new Date().getHours() < 12 ? '上午好' : new Date().getHours() < 18 ? '下午好' : '晚上好')
const recentTickets = computed(() => tickets.value.slice(0, 5))
const waitingStatuses = ['quoted', 'paying', 'confirming']
const metrics = computed(() => [
  { label: '待我操作', value: tickets.value.filter(t => waitingStatuses.includes(t.status)).length + pendingOrders.value.length, icon: markRaw(Clock), onClick: () => router.push('/ticket/list') },
  { label: '处理中', value: tickets.value.filter(t => t.status === 'processing').length, icon: markRaw(Tickets), onClick: () => router.push('/ticket/list') },
  { label: '待验收', value: tickets.value.filter(t => t.status === 'confirming').length, icon: markRaw(CircleCheck), onClick: () => router.push('/ticket/list') },
])
const todos = computed(() => {
  const result: any[] = []
  tickets.value.filter(t => ['quoted', 'confirming'].includes(t.status)).slice(0, 4).forEach(ticket => {
    const confirming = ticket.status === 'confirming'
    result.push({
      key: `ticket-${ticket.id}`,
      statusText: confirming ? '待验收' : '待确认报价',
      tagType: confirming ? 'success' : 'warning',
      title: ticket.title,
      meta: `工单 #${ticket.id.slice(0, 8)} · ${formatDate(ticket.created_at)}`,
      actionText: confirming ? '验收服务' : '查看报价',
      primary: confirming,
      action: () => router.push(`/ticket/detail/${ticket.id}`),
    })
  })
  pendingOrders.value.slice(0, 4).forEach(order => result.push({
    key: `order-${order.id}`,
    statusText: '待支付', tagType: 'danger', title: order.order_no,
    meta: `应付 ¥${(order.total_amount / 100).toFixed(2)} · ${formatDate(order.created_at)}`,
    actionText: '去支付', primary: true, action: () => router.push(`/payment/${order.id}`),
  }))
  return result.slice(0, 6)
})
const formatDate = (value?: string) => value ? value.replace('T', ' ').slice(0, 16) : '-'

onMounted(async () => {
  loading.value = true
  try {
    const [ticketResult, orderResult] = await Promise.all([
      ticketApi.myList({ page: 1, size: 100 }),
      orderApi.myList({ page: 1, size: 20, status: 'pending' }),
    ])
    tickets.value = ticketResult.data?.rows || []
    pendingOrders.value = orderResult.data?.rows || []
  } finally { loading.value = false }
})
</script>

<style scoped>
.home-page { max-width: 1240px; margin: 0 auto; }
.metric-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 22px; }
.metric { position: relative; min-height: 116px; padding: 18px 20px; text-align: left; border: 1px solid #dbe3ee; border-radius: 6px; background: #fff; cursor: pointer; }
.metric:hover { border-color: var(--color-primary-light); background: #fbfdff; }
.metric-label { display: block; color: var(--text-secondary); font-size: 13px; }
.metric strong { display: block; margin-top: 8px; color: var(--text-primary); font-size: 30px; line-height: 1; font-variant-numeric: tabular-nums; }
.metric .el-icon { position: absolute; right: 18px; top: 22px; width: 38px; height: 38px; border-radius: 4px; background: var(--color-primary-bg); color: var(--color-primary); font-size: 20px; }
.workspace-grid { display: grid; grid-template-columns: minmax(340px, .78fr) minmax(520px, 1.45fr); gap: 18px; align-items: start; }
.panel { overflow: hidden; border: 1px solid #dbe3ee; border-radius: 6px; background: #fff; }
.panel-header { min-height: 62px; padding: 14px 18px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #e2e8f0; }
.panel-header h3 { margin: 0; font-size: 16px; }
.panel-header span { color: var(--text-secondary); font-size: 12px; }
.todo-item { display: flex; align-items: center; justify-content: space-between; gap: 14px; padding: 16px 18px; border-bottom: 1px solid #eef2f7; }
.todo-item:last-child { border-bottom: 0; }
.todo-main { display: flex; min-width: 0; flex-direction: column; align-items: flex-start; gap: 7px; }
.todo-main strong { width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; }
.todo-main span { color: var(--text-secondary); font-size: 12px; }
.quiet-empty { min-height: 180px; display: flex; align-items: center; justify-content: center; gap: 14px; color: var(--text-secondary); }
.quiet-empty .el-icon { font-size: 28px; color: var(--color-success); }
.quiet-empty div { display: flex; flex-direction: column; }
.quiet-empty strong { color: var(--text-primary); font-size: 14px; }
.quiet-empty span { font-size: 12px; }
.quiet-empty.compact { min-height: 150px; }
.link-button { padding: 0; border: 0; background: transparent; color: var(--text-primary); cursor: pointer; font: inherit; }
.link-button:hover { color: var(--color-primary); }
@media (max-width: 900px) { .metric-grid { grid-template-columns: 1fr; } .workspace-grid { grid-template-columns: 1fr; } }
</style>
