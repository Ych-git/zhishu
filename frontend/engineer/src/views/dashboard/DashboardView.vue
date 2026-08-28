<template>
  <div class="dashboard-page">
    <div class="page-header"><div><h2>工程师工作台</h2><p class="subtitle">按时限处理报价和服务工单</p></div></div>
    <div class="metric-grid" v-loading="loading">
      <div v-for="metric in metrics" :key="metric.label" class="metric" :class="metric.tone"><span>{{ metric.label }}</span><strong>{{ metric.value }}</strong><el-icon><component :is="metric.icon" /></el-icon></div>
    </div>
    <div class="dashboard-grid">
      <section class="panel queue-panel">
        <div class="panel-header"><div><h3>任务队列</h3><span>按处理时限和优先级排序</span></div><el-button link type="primary" @click="router.push('/ticket/list')">全部工单</el-button></div>
        <div v-if="tasks.length" class="task-list">
          <article v-for="task in tasks" :key="task.key" class="task" :class="task.tone">
            <div class="task-content"><div class="task-title"><el-tag :type="task.tagType" size="small">{{ task.badge }}</el-tag><strong>{{ task.title }}</strong></div><div class="task-meta"><span>{{ task.meta }}</span><span v-if="task.deadline" class="deadline"><el-icon><Clock /></el-icon>{{ task.deadline }}</span></div></div>
            <el-button :type="task.primary ? 'primary' : 'default'" @click="task.action">{{ task.actionText }}</el-button>
          </article>
        </div>
        <div v-else-if="!loading" class="quiet-empty"><el-icon><CircleCheck /></el-icon><div><strong>当前没有待处理任务</strong><span>新的派单和处理中工单会出现在这里</span></div></div>
      </section>
      <aside class="panel status-panel">
        <div class="panel-header"><div><h3>当前负载</h3><span>本人负责工单</span></div></div>
        <div class="load-summary"><strong>{{ activeTickets.length }}</strong><span>个进行中工单</span></div>
        <dl class="load-list"><div><dt>处理中</dt><dd>{{ tickets.filter(t => t.status === 'processing').length }}</dd></div><div><dt>待客户验收</dt><dd>{{ tickets.filter(t => t.status === 'confirming').length }}</dd></div><div><dt>待报价派单</dt><dd>{{ pendingDispatches.length }}</dd></div><div><dt>已完成</dt><dd>{{ tickets.filter(t => t.status === 'completed').length }}</dd></div></dl>
        <el-button class="knowledge-entry" @click="router.push('/knowledge')"><el-icon><Reading /></el-icon>打开知识检索与 AI 问答</el-button>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, markRaw, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { CircleCheck, Clock, Document, Reading, Tickets, Warning } from '@element-plus/icons-vue'
import { engineerTicketApi } from '@/api/ticket'
import { engineerQuotationApi } from '@/api/quotation'

const router = useRouter(); const loading = ref(false); const tickets = ref<any[]>([]); const dispatches = ref<any[]>([])
const pendingDispatches = computed(() => dispatches.value.filter(item => item.status === 'pending'))
const activeTickets = computed(() => tickets.value.filter(item => ['processing', 'confirming'].includes(item.status)))
const expiringDispatches = computed(() => pendingDispatches.value.filter(item => remainingMinutes(item.expire_time) <= 30))
const metrics = computed(() => [
  { label: '今日完成', value: tickets.value.filter(t => t.status === 'completed' && isToday(t.close_time)).length, icon: markRaw(CircleCheck), tone: 'success' },
  { label: '处理中', value: tickets.value.filter(t => t.status === 'processing').length, icon: markRaw(Tickets), tone: 'primary' },
  { label: '待报价', value: pendingDispatches.value.length, icon: markRaw(Document), tone: 'info' },
  { label: '即将过期', value: expiringDispatches.value.length, icon: markRaw(Warning), tone: 'danger' },
])
const tasks = computed(() => {
  const rows: any[] = pendingDispatches.value.map(item => ({
    key: `dispatch-${item.id}`, badge: remainingMinutes(item.expire_time) <= 30 ? '紧急' : '待报价', tagType: remainingMinutes(item.expire_time) <= 30 ? 'danger' : 'warning',
    title: item.ticket_title || `工单 #${item.ticket_id?.slice(0, 8)}`, meta: item.ticket_category || '未分类', deadline: deadlineText(item.expire_time),
    tone: remainingMinutes(item.expire_time) <= 30 ? 'danger' : 'warning', primary: true, actionText: '去报价', action: () => router.push(`/dispatch/ticket/${item.ticket_id}`),
  }))
  activeTickets.value.forEach(item => rows.push({ key: `ticket-${item.id}`, badge: item.status === 'confirming' ? '待确认' : '处理中', tagType: item.status === 'confirming' ? 'success' : 'primary', title: item.title, meta: `${item.priority} · ${item.category || '未分类'}`, deadline: '', tone: 'normal', primary: item.status === 'processing', actionText: item.status === 'processing' ? '继续处理' : '查看详情', action: () => router.push(`/ticket/detail/${item.id}`) }))
  return rows.slice(0, 8)
})
const isToday = (value?: string) => !!value && new Date(value).toDateString() === new Date().toDateString()
function remainingMinutes(value?: string) { if (!value) return Number.POSITIVE_INFINITY; return Math.max(0, Math.floor((new Date(value).getTime() - Date.now()) / 60000)) }
function deadlineText(value?: string) { const minutes = remainingMinutes(value); if (!Number.isFinite(minutes)) return '未设置时限'; if (minutes < 60) return `剩余 ${minutes} 分钟`; return `剩余 ${Math.floor(minutes / 60)} 小时 ${minutes % 60} 分钟` }
onMounted(async () => { loading.value = true; try { const [ticketResult, dispatchResult] = await Promise.all([engineerTicketApi.list({ page: 1, size: 100 }), engineerQuotationApi.getDispatches()]); tickets.value = ticketResult.data?.rows || []; dispatches.value = Array.isArray(dispatchResult.data) ? dispatchResult.data : [] } finally { loading.value = false } })
</script>

<style scoped>
.dashboard-page { max-width: 1240px; margin: 0 auto; }.metric-grid { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 16px; margin-bottom: 20px; }.metric { position: relative; min-height: 112px; padding: 18px 20px; border: 1px solid #dbe3ee; background: #fff; }.metric span { color: var(--text-secondary); font-size: 13px; }.metric strong { display: block; margin-top: 8px; font-size: 28px; font-variant-numeric: tabular-nums; }.metric .el-icon { position: absolute; right: 18px; top: 18px; width: 38px; height: 38px; background: var(--color-primary-bg); color: var(--color-primary); }.metric.danger { border-color: #fecaca; }.metric.danger .el-icon { background: var(--color-danger-bg); color: var(--color-danger); }
.dashboard-grid { display: grid; grid-template-columns: minmax(0, 1.8fr) minmax(280px, .72fr); gap: 18px; align-items: start; }.panel { border: 1px solid #dbe3ee; background: #fff; }.panel-header { min-height: 64px; display: flex; align-items: center; justify-content: space-between; padding: 14px 18px; border-bottom: 1px solid #e2e8f0; }.panel-header h3 { margin: 0; font-size: 16px; }.panel-header span { color: var(--text-secondary); font-size: 12px; }
.task { min-height: 92px; padding: 15px 18px; display: flex; align-items: center; justify-content: space-between; gap: 16px; border-left: 3px solid #cbd5e1; border-bottom: 1px solid #eef2f7; }.task.warning { border-left-color: var(--color-warning); }.task.danger { border-left-color: var(--color-danger); }.task-content { min-width: 0; }.task-title { display: flex; align-items: center; gap: 9px; }.task-title strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; }.task-meta { display: flex; gap: 16px; margin-top: 9px; color: var(--text-secondary); font-size: 12px; }.deadline { display: flex; align-items: center; gap: 4px; }.task.danger .deadline { color: var(--color-danger); font-weight: 600; }
.load-summary { padding: 24px 20px 14px; }.load-summary strong { display: block; font-size: 36px; line-height: 1; }.load-summary span { color: var(--text-secondary); font-size: 12px; }.load-list { padding: 0 20px; }.load-list div { display: flex; justify-content: space-between; padding: 11px 0; border-bottom: 1px solid #eef2f7; font-size: 13px; }.load-list dt { color: var(--text-secondary); }.load-list dd { font-weight: 600; }.knowledge-entry { width: calc(100% - 40px); margin: 20px; }
.quiet-empty { min-height: 210px; display: flex; align-items: center; justify-content: center; gap: 12px; }.quiet-empty .el-icon { color: var(--color-success); font-size: 28px; }.quiet-empty div { display: flex; flex-direction: column; }.quiet-empty span { color: var(--text-secondary); font-size: 12px; }
@media (max-width: 980px) { .metric-grid { grid-template-columns: repeat(2,1fr); }.dashboard-grid { grid-template-columns: 1fr; } }
</style>
