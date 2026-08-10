<template>
  <div class="dashboard-page">
    <div class="welcome-banner">
      <div class="welcome-content">
        <h1>智枢管理后台</h1>
        <p>AI 驱动的企业级售后服务与故障协同平台</p>
      </div>
      <div class="welcome-art">
        <div class="art-circle c1"></div>
        <div class="art-circle c2"></div>
      </div>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="6" :xs="12" :sm="12" :md="6" v-for="s in statCards" :key="s.label">
        <div class="stat-card" :class="s.status" v-loading="s.loading">
          <div class="stat-label">{{ s.label }}</div>
          <div class="stat-value">{{ s.value }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- 工单分布 + 快捷操作 -->
    <el-row :gutter="16" style="margin-bottom:24px">
      <el-col :span="12" :xs="24" :md="12">
        <div class="content-card" style="padding:20px">
          <div class="section-title">工单状态分布</div>
          <div ref="chartRef" style="height:360px"></div>
        </div>
      </el-col>
      <el-col :span="12" :xs="24" :md="12">
        <div class="section-title">快捷操作</div>
        <el-row :gutter="12">
          <el-col :span="12" :xs="24" :md="12" v-for="item in quickLinks" :key="item.path">
            <div class="content-card quick-card" @click="$router.push(item.path)">
              <div class="qc-icon" :style="{ background: item.bg, color: item.color }">
                <el-icon :size="24"><component :is="item.icon" /></el-icon>
              </div>
              <div class="qc-text">
                <strong>{{ item.label }}</strong>
                <span>{{ item.desc }}</span>
              </div>
            </div>
          </el-col>
        </el-row>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted, nextTick, markRaw } from 'vue'
import { Tickets, Goods, Collection, User, Document } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import httpClient from '@/api/client'

const chartRef = ref<HTMLElement>()
let chartInst: echarts.ECharts | null = null

const STATUS_LABELS: Record<string, string> = {
  pending: '待受理', quoting: '待报价', quoted: '已报价', paying: '待支付',
  manual_dispatch: '待人工派单', processing: '处理中',
  confirming: '待确认', completed: '已完成', cancelled: '已取消',
}
const STATUS_COLORS: Record<string, string> = {
  pending: '#909399', quoting: '#fa8c16', quoted: '#fa8c16', paying: '#fa8c16',
  manual_dispatch: '#ff4d4f', processing: '#1890ff',
  confirming: '#52c41a', completed: '#52c41a', cancelled: '#b0b0b0',
}
const LABEL_COLORS: Record<string, string> = Object.fromEntries(
  Object.entries(STATUS_COLORS).map(([k, c]) => [STATUS_LABELS[k], c])
)

const statCards = reactive([
  { label: '工单总数', value: '—', status: 'primary', loading: false },
  { label: '处理中', value: '—', status: 'info', loading: false },
  { label: '待审核草稿', value: '—', status: 'warning', loading: false },
  { label: '知识库文章', value: '—', status: 'success', loading: false },
])

const quickLinks = [
  { path: '/ticket/list', label: '工单管理', desc: '查看和处理所有工单', icon: markRaw(Tickets), bg: 'var(--color-primary-bg)', color: 'var(--color-primary)' },
  { path: '/order/list', label: '订单管理', desc: '管理服务订单和支付', icon: markRaw(Goods), bg: 'var(--color-success-bg)', color: 'var(--color-success)' },
  { path: '/knowledge/drafts', label: '草稿审核', desc: '审核 AI 生成的工单总结草稿', icon: markRaw(Collection), bg: 'var(--color-warning-bg)', color: 'var(--color-warning)' },
  { path: '/knowledge/list', label: '知识库管理', desc: '管理已发布的知识文章', icon: markRaw(Collection), bg: 'var(--color-info-bg)', color: 'var(--color-info)' },
  { path: '/user/list', label: '用户管理', desc: '管理用户和工程师档案', icon: markRaw(User), bg: 'var(--color-danger-bg)', color: 'var(--color-danger)' },
  { path: '/audit/list', label: '审计日志', desc: '查看系统操作审计记录', icon: markRaw(Document), bg: '#f5f6fa', color: '#636e72' },
]

function renderChart(data: { name: string; value: number }[]) {
  if (!chartRef.value) return
  if (chartInst) chartInst.dispose()
  chartInst = echarts.init(chartRef.value)
  const sorted = [...data].sort((a, b) => b.value - a.value)
  chartInst.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 100, right: 30, top: 10, bottom: 10 },
    xAxis: { type: 'value', axisLabel: { fontSize: 11 } },
    yAxis: { type: 'category', data: sorted.map(d => d.name), axisLabel: { fontSize: 11 }, inverse: true },
    series: [{
      type: 'bar', barWidth: 16,
      itemStyle: { borderRadius: [0, 4, 4, 0] },
      data: sorted.map(d => ({ value: d.value, itemStyle: { color: LABEL_COLORS[d.name] || '#ccc' } })),
    }],
  })
}

onMounted(async () => {
  const statusKeys = Object.keys(STATUS_LABELS)
  const requests = [
    httpClient.get('/admin/tickets', { params: { size: 1 } }),
    httpClient.get('/admin/tickets', { params: { status: 'processing', size: 1 } }),
    httpClient.get('/admin/knowledge/drafts', { params: { size: 1 } }),
    httpClient.get('/admin/knowledge', { params: { size: 1 } }),
    ...statusKeys.map(s => httpClient.get('/admin/tickets', { params: { status: s, size: 1 } })),
  ]
  const results = await Promise.allSettled(requests)

  if (results[0].status === 'fulfilled') statCards[0].value = String(results[0].value.data?.total ?? '—')
  if (results[1].status === 'fulfilled') statCards[1].value = String(results[1].value.data?.total ?? '—')
  if (results[2].status === 'fulfilled') statCards[2].value = String(results[2].value.data?.total ?? '—')
  if (results[3].status === 'fulfilled') statCards[3].value = String(results[3].value.data?.total ?? '—')

  const chartData: { name: string; value: number }[] = []
  for (let i = 0; i < statusKeys.length; i++) {
    const r = results[4 + i]
    if (r.status === 'fulfilled') {
      const count = r.value.data?.total || 0
      if (count > 0) chartData.push({ name: STATUS_LABELS[statusKeys[i]], value: count })
    }
  }
  await nextTick()
  renderChart(chartData)
})

onUnmounted(() => { if (chartInst) { chartInst.dispose(); chartInst = null } })
</script>

<style scoped>
.dashboard-page { max-width: 1200px; margin: 0 auto; }

.welcome-banner {
  background: var(--gradient-primary);
  border-radius: var(--radius-xl);
  padding: 32px 36px;
  color: #fff;
  position: relative;
  overflow: hidden;
  margin-bottom: 24px;
  box-shadow: 0 8px 32px rgba(108,92,231,.25);
}
.welcome-content h1 { font-size: 22px; font-weight: 700; margin: 0 0 6px; }
.welcome-content p { font-size: 14px; opacity: .85; margin: 0; }
.welcome-art { position: absolute; right: 0; top: 0; bottom: 0; width: 200px; }
.art-circle { position: absolute; border-radius: 50%; background: rgba(255,255,255,.1); }
.art-circle.c1 { width: 140px; height: 140px; right: -20px; top: -30px; }
.art-circle.c2 { width: 90px; height: 90px; right: 60px; bottom: -20px; }

.stat-row { margin-bottom: 24px; }
.stat-card {
  background: var(--bg-card); border-radius: var(--radius-lg); padding: 20px 24px;
  box-shadow: var(--shadow-sm); transition: var(--transition); position: relative; overflow: hidden;
}
.stat-card::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px; }
.stat-card.primary::before { background: var(--gradient-primary); }
.stat-card.info::before { background: var(--gradient-info); }
.stat-card.warning::before { background: var(--gradient-warning); }
.stat-card.success::before { background: var(--gradient-success); }
.stat-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-card-hover); }
.stat-label { font-size: 13px; color: var(--text-secondary); margin-bottom: 8px; }
.stat-value { font-size: 32px; font-weight: 800; color: var(--text-primary); font-variant-numeric: tabular-nums; }

.section-title { font-size: 16px; font-weight: 600; color: var(--text-primary); margin-bottom: 12px; }

.quick-card {
  display: flex; align-items: center; gap: 16px; padding: 20px 24px;
  cursor: pointer; transition: all .2s; margin-bottom: 16px;
}
.quick-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-lg); }
.qc-icon { width: 52px; height: 52px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.qc-text strong { display: block; font-size: 14px; color: var(--text-primary); margin-bottom: 4px; }
.qc-text span { font-size: 12px; color: var(--text-secondary); }
</style>
