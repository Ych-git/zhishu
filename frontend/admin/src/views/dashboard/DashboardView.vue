<template>
  <div class="dashboard-page">
    <div class="page-header"><div><h2>管理概览</h2><p class="subtitle">优先处理业务异常、知识审核和失败任务</p></div><el-button :icon="Refresh" :loading="loading" @click="load">刷新</el-button></div>
    <section class="attention-section">
      <div class="section-label"><el-icon><Warning /></el-icon><strong>待处理事项</strong></div>
      <div class="metric-grid">
        <button v-for="metric in metrics" :key="metric.label" type="button" class="metric" :class="metric.tone" @click="$router.push(metric.path)"><span>{{ metric.label }}</span><strong>{{ metric.value }}</strong><small>{{ metric.description }}</small><el-icon><component :is="metric.icon" /></el-icon></button>
      </div>
    </section>
    <div class="dashboard-grid">
      <section class="panel status-panel">
        <div class="panel-header"><div><h3>工单状态分布</h3><span>当前全部工单</span></div><el-button link type="primary" @click="$router.push('/ticket/list')">查看工单</el-button></div>
        <div v-loading="loading" class="status-list">
          <div v-for="item in statusRows" :key="item.key" class="status-row"><div class="status-name"><span class="status-dot" :style="{background:item.color}"></span><span>{{ item.label }}</span></div><div class="status-bar"><i :style="{width:item.percent+'%', background:item.color}"></i></div><strong>{{ item.value }}</strong></div>
          <el-empty v-if="!statusRows.length && !loading" description="暂无工单统计" />
        </div>
      </section>
      <section class="panel audit-panel">
        <div class="panel-header"><div><h3>最近审计操作</h3><span>关键管理动作</span></div><el-button link type="primary" @click="$router.push('/audit/list')">查看全部</el-button></div>
        <div v-loading="loading" class="audit-list">
          <article v-for="row in audits" :key="row.id"><span class="audit-icon"><el-icon><Document /></el-icon></span><div><strong>{{ row.operator_name || '系统' }} · {{ row.action }}</strong><p>{{ targetLabel(row.target_type) }} {{ row.target_id ? '#' + row.target_id.slice(0, 8) : '' }}</p><time>{{ formatTime(row.created_at) }}</time></div></article>
          <div v-if="!audits.length && !loading" class="empty-audit">暂无审计记录</div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, markRaw, onMounted, ref } from 'vue'
import { Collection, Document, Refresh, Setting, Tickets, Warning } from '@element-plus/icons-vue'
import httpClient from '@/api/client'
import { auditApi } from '@/api/audit'

const loading = ref(false); const ticketStats = ref<Record<string, number>>({}); const draftTotal = ref(0); const failedTasks = ref(0); const audits = ref<any[]>([])
const metrics = computed(() => [
  { label: '待人工派单', value: ticketStats.value.manual_dispatch || 0, description: '需要管理员介入', path: '/ticket/list', tone: 'primary', icon: markRaw(Tickets) },
  { label: '处理中工单', value: ticketStats.value.processing || 0, description: '当前服务进行中', path: '/ticket/list', tone: 'normal', icon: markRaw(Tickets) },
  { label: '知识候选审核', value: draftTotal.value, description: '等待审核入库', path: '/knowledge/drafts', tone: 'warning', icon: markRaw(Collection) },
  { label: '失败异步任务', value: failedTasks.value, description: failedTasks.value ? '需要人工恢复' : '系统运行正常', path: '/operations', tone: failedTasks.value ? 'danger' : 'success', icon: markRaw(Setting) },
])
const statusMap: Record<string, {label:string;color:string}> = { pending:{label:'待受理',color:'#64748b'}, quoting:{label:'待报价',color:'#f59e0b'}, quoted:{label:'待选价',color:'#d97706'}, paying:{label:'待支付',color:'#fb7185'}, manual_dispatch:{label:'待人工派单',color:'#ef4444'}, processing:{label:'处理中',color:'#1677ff'}, confirming:{label:'待验收',color:'#0d9488'}, completed:{label:'已完成',color:'#22c55e'}, cancelled:{label:'已取消',color:'#94a3b8'} }
const statusRows = computed(() => { const total = Object.values(ticketStats.value).reduce((sum, value) => sum + value, 0); return Object.entries(ticketStats.value).filter(([,value]) => value > 0).map(([key,value]) => ({ key, value, label: statusMap[key]?.label || key, color: statusMap[key]?.color || '#94a3b8', percent: total ? Math.max(4, Math.round(value / total * 100)) : 0 })).sort((a,b) => b.value-a.value) })
const formatTime = (value?: string) => value ? value.replace('T',' ').slice(0,16) : '-'
const targetLabel = (value?: string) => ({ ticket:'工单', order:'订单', quotation:'报价', user:'用户', knowledge:'知识', knowledge_article:'文章' }[value || ''] || value || '系统')
onMounted(load)
async function load() {
  loading.value = true
  try {
    const results = await Promise.allSettled([
      httpClient.get('/admin/statistics/ticket'),
      httpClient.get('/admin/knowledge/drafts', { params: { page: 1, size: 1 } }),
      httpClient.get('/admin/celery-tasks', { params: { status: 'failed', page: 1, size: 1 } }),
      auditApi.list({ page: 1, size: 6 }),
    ])
    if (results[0].status === 'fulfilled') ticketStats.value = results[0].value.data?.by_status || {}
    if (results[1].status === 'fulfilled') draftTotal.value = results[1].value.data?.total || 0
    if (results[2].status === 'fulfilled') failedTasks.value = results[2].value.data?.total || 0
    if (results[3].status === 'fulfilled') audits.value = results[3].value.data?.rows || []
  } finally { loading.value = false }
}
</script>

<style scoped>
.dashboard-page { max-width: 1240px; margin: 0 auto; }.attention-section { margin-bottom: 20px; }.section-label { display: flex; align-items: center; gap: 7px; margin-bottom: 12px; font-size: 14px; }.section-label .el-icon { color: var(--color-danger); }
.metric-grid { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 16px; }.metric { position: relative; min-height: 126px; padding: 18px 20px; text-align: left; border: 1px solid #dbe3ee; background:#fff; cursor:pointer; }.metric:hover { border-color:#94a3b8; }.metric > span { display:block; color:var(--text-secondary); font-size:13px; }.metric > strong { display:block; margin-top:8px; font-size:30px; line-height:1; font-variant-numeric:tabular-nums; }.metric > small { display:block; margin-top:10px; color:var(--text-hint); }.metric > .el-icon { position:absolute; right:18px; top:18px; width:38px; height:38px; background:#f1f5f9; color:var(--color-primary); }.metric.danger { border-color:#fecaca; }.metric.danger > strong,.metric.danger > .el-icon { color:var(--color-danger); }.metric.danger > .el-icon { background:var(--color-danger-bg); }.metric.success > .el-icon { color:var(--color-success); background:var(--color-success-bg); }.metric.warning > .el-icon { color:var(--color-warning-dark); background:var(--color-warning-bg); }
.dashboard-grid { display:grid; grid-template-columns:minmax(0,1.5fr) minmax(360px,.8fr); gap:18px; align-items:start; }.panel { border:1px solid #dbe3ee; background:#fff; }.panel-header { min-height:64px; display:flex; align-items:center; justify-content:space-between; padding:14px 18px; border-bottom:1px solid #e2e8f0; }.panel-header h3 { margin:0; font-size:16px; }.panel-header span { color:var(--text-secondary); font-size:12px; }
.status-list { min-height:320px; padding:20px 18px; }.status-row { display:grid; grid-template-columns:120px minmax(120px,1fr) 42px; gap:14px; align-items:center; min-height:38px; }.status-name { display:flex; align-items:center; gap:8px; font-size:13px; }.status-dot { width:8px; height:8px; border-radius:50%; }.status-bar { height:8px; overflow:hidden; background:#eef2f7; }.status-bar i { display:block; height:100%; }.status-row > strong { text-align:right; font-size:13px; }
.audit-list article { min-height:82px; display:flex; gap:12px; padding:14px 18px; border-bottom:1px solid #eef2f7; }.audit-icon { width:32px; height:32px; flex:0 0 32px; display:flex; align-items:center; justify-content:center; border-radius:50%; background:#f1f5f9; color:var(--color-primary); }.audit-list article div { min-width:0; }.audit-list strong { display:block; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-size:13px; }.audit-list p,.audit-list time { margin:3px 0 0; color:var(--text-secondary); font-size:11px; }.empty-audit { padding:60px 20px; text-align:center; color:var(--text-secondary); }
@media (max-width:1050px) { .metric-grid { grid-template-columns:repeat(2,1fr); }.dashboard-grid { grid-template-columns:1fr; } }
</style>
