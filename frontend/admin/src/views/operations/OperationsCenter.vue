<template>
  <div class="operations-page">
    <div class="page-header">
      <div>
        <h2>运行中心</h2>
        <p class="subtitle">监控异步任务与系统消息投递状态</p>
      </div>
      <el-button :icon="Refresh" :loading="loading" @click="loadCurrent">刷新状态</el-button>
    </div>

    <div class="summary-strip">
      <div class="summary-item"><span>当前列表</span><strong>{{ activeLabel }}</strong></div>
      <div class="summary-item"><span>失败记录</span><strong class="danger-text">{{ failedCount }}</strong></div>
      <div class="summary-item"><span>最后刷新</span><strong>{{ refreshedAt || '-' }}</strong></div>
    </div>

    <el-tabs v-model="activeTab" @tab-change="loadCurrent">
      <el-tab-pane label="Celery 任务" name="celery">
        <div class="toolbar"><el-select v-model="celeryStatus" style="width:150px" @change="loadCurrent"><el-option label="失败" value="failed" /><el-option label="处理中" value="running" /><el-option label="成功" value="success" /><el-option label="已重试" value="retried" /></el-select></div>
        <el-table :data="celeryRows" stripe v-loading="loading" class="data-table">
          <el-table-column prop="task_name" label="任务名称" min-width="210" />
          <el-table-column prop="task_id" label="任务 ID" min-width="170"><template #default="{row}"><span class="mono">{{ shortId(row.task_id) }}</span></template></el-table-column>
          <el-table-column label="状态" width="90"><template #default="{row}"><el-tag :type="tagType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag></template></el-table-column>
          <el-table-column prop="retries" label="重试" width="70" />
          <el-table-column label="创建时间" width="170"><template #default="{row}">{{ formatTime(row.created_at) }}</template></el-table-column>
          <el-table-column label="错误摘要" min-width="260"><template #default="{row}"><span class="error-text">{{ row.error || '-' }}</span></template></el-table-column>
          <el-table-column label="操作" width="130" fixed="right"><template #default="{row}"><el-button link type="primary" @click="openDetails(row)">详情</el-button><el-button v-if="row.status === 'failed'" link type="warning" :loading="retryingId === row.id" @click="retryCelery(row)">重试</el-button></template></el-table-column>
        </el-table>
        <el-empty v-if="!celeryRows.length && !loading" description="当前状态没有任务" />
        <el-pagination v-if="celeryTotal > size" v-model:current-page="celeryPage" :page-size="size" :total="celeryTotal" layout="total, prev, pager, next" @current-change="loadCurrent" />
      </el-tab-pane>

      <el-tab-pane label="Outbox 事件" name="outbox">
        <div class="toolbar"><el-select v-model="outboxStatus" style="width:150px" @change="loadCurrent"><el-option label="失败" value="failed" /><el-option label="待投递" value="pending" /><el-option label="已投递" value="published" /></el-select></div>
        <el-table :data="outboxRows" stripe v-loading="loading" class="data-table">
          <el-table-column prop="event_type" label="事件类型" min-width="210" />
          <el-table-column prop="dedup_key" label="去重键" min-width="180"><template #default="{row}"><span class="mono">{{ shortId(row.dedup_key) }}</span></template></el-table-column>
          <el-table-column label="状态" width="90"><template #default="{row}"><el-tag :type="row.status === 'failed' ? 'danger' : 'info'" size="small">{{ row.status }}</el-tag></template></el-table-column>
          <el-table-column prop="attempts" label="尝试" width="70" />
          <el-table-column label="创建时间" width="170"><template #default="{row}">{{ formatTime(row.created_at) }}</template></el-table-column>
          <el-table-column label="最后错误" min-width="260"><template #default="{row}"><span class="error-text">{{ row.last_error || '-' }}</span></template></el-table-column>
          <el-table-column label="操作" width="130" fixed="right"><template #default="{row}"><el-button link type="primary" @click="openDetails(row)">详情</el-button><el-button v-if="row.status === 'failed'" link type="warning" :loading="retryingId === row.id" @click="retryOutbox(row)">重试</el-button></template></el-table-column>
        </el-table>
        <el-empty v-if="!outboxRows.length && !loading" description="当前状态没有事件" />
        <el-pagination v-if="outboxTotal > size" v-model:current-page="outboxPage" :page-size="size" :total="outboxTotal" layout="total, prev, pager, next" @current-change="loadCurrent" />
      </el-tab-pane>

      <el-tab-pane label="AI 任务历史" name="ai">
        <div class="toolbar"><el-select v-model="aiStatus" clearable placeholder="全部状态" style="width:150px" @change="loadCurrent"><el-option label="处理中" :value="0" /><el-option label="成功" :value="1" /><el-option label="失败" :value="2" /></el-select></div>
        <el-table :data="aiRows" stripe v-loading="loading" class="data-table">
          <el-table-column prop="type" label="任务类型" width="130" />
          <el-table-column prop="business_id" label="关联业务" min-width="210"><template #default="{row}"><span class="mono">{{ row.business_id ? shortId(row.business_id) : '-' }}</span></template></el-table-column>
          <el-table-column label="状态" width="90"><template #default="{row}"><el-tag :type="aiTagType(row.status)" size="small">{{ aiStatusLabel(row.status) }}</el-tag></template></el-table-column>
          <el-table-column label="创建时间" width="170"><template #default="{row}">{{ formatTime(row.created_at) }}</template></el-table-column>
          <el-table-column label="错误" min-width="260"><template #default="{row}"><span class="error-text">{{ row.error_message || '-' }}</span></template></el-table-column>
          <el-table-column label="操作" width="90"><template #default="{row}"><el-button link type="primary" @click="openDetails(row)">详情</el-button></template></el-table-column>
        </el-table>
        <el-empty v-if="!aiRows.length && !loading" description="没有 AI 任务记录" />
        <el-pagination v-if="aiTotal > size" v-model:current-page="aiPage" :page-size="size" :total="aiTotal" layout="total, prev, pager, next" @current-change="loadCurrent" />
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="detailVisible" title="执行详情" width="720px">
      <pre class="detail-json">{{ detailText }}</pre>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { operationsApi } from '@/api/operations'

const activeTab = ref('celery')
const loading = ref(false)
const retryingId = ref('')
const refreshedAt = ref('')
const size = 20
const celeryStatus = ref('failed'); const celeryPage = ref(1); const celeryTotal = ref(0); const celeryRows = ref<any[]>([])
const outboxStatus = ref('failed'); const outboxPage = ref(1); const outboxTotal = ref(0); const outboxRows = ref<any[]>([])
const aiStatus = ref<number | undefined>(); const aiPage = ref(1); const aiTotal = ref(0); const aiRows = ref<any[]>([])
const detailVisible = ref(false); const detail = ref<unknown>(null)
const activeLabel = computed(() => activeTab.value === 'celery' ? 'Celery 任务' : activeTab.value === 'outbox' ? 'Outbox 事件' : 'AI 任务历史')
const failedCount = computed(() => activeTab.value === 'celery' ? celeryTotal.value : activeTab.value === 'outbox' ? outboxTotal.value : aiRows.value.filter(row => row.status === 2).length)
const detailText = computed(() => JSON.stringify(detail.value, null, 2))
const formatTime = (value?: string | null) => value ? value.replace('T', ' ').slice(0, 19) : '-'
const shortId = (value: string) => value ? `${value.slice(0, 8)}...` : '-'
const statusLabel = (value: string) => ({ failed: '失败', running: '处理中', success: '成功', retried: '已重试' }[value] || value)
const tagType = (value: string) => value === 'failed' ? 'danger' : value === 'success' ? 'success' : 'warning'
const aiStatusLabel = (value: number) => ({ 0: '处理中', 1: '成功', 2: '失败' }[value] || String(value))
const aiTagType = (value: number) => value === 1 ? 'success' : value === 2 ? 'danger' : 'warning'

onMounted(loadCurrent)
async function loadCurrent() {
  loading.value = true
  try {
    if (activeTab.value === 'celery') {
      const r = await operationsApi.celeryTasks({ status: celeryStatus.value, page: celeryPage.value, size })
      celeryRows.value = r.data?.rows || []; celeryTotal.value = r.data?.total || 0
    } else if (activeTab.value === 'outbox') {
      const r = await operationsApi.outboxEvents({ status: outboxStatus.value, page: outboxPage.value, size })
      outboxRows.value = r.data?.rows || []; outboxTotal.value = r.data?.total || 0
    } else {
      const r = await operationsApi.aiTasks({ status: aiStatus.value, page: aiPage.value, size })
      aiRows.value = r.data?.rows || []; aiTotal.value = r.data?.total || 0
    }
    refreshedAt.value = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } finally { loading.value = false }
}
function openDetails(row: unknown) { detail.value = row; detailVisible.value = true }
async function retryCelery(row: any) {
  try { await ElMessageBox.confirm('确认重新投递这个失败任务？', '重试确认', { type: 'warning' }) } catch { return }
  retryingId.value = row.id
  try { await operationsApi.retryCeleryTask(row.id); ElMessage.success('任务已重新投递'); await loadCurrent() } finally { retryingId.value = '' }
}
async function retryOutbox(row: any) {
  try { await ElMessageBox.confirm('确认重新投递这个失败事件？', '重试确认', { type: 'warning' }) } catch { return }
  retryingId.value = row.id
  try { await operationsApi.retryOutboxEvent(row.id); ElMessage.success('事件已重新投递'); await loadCurrent() } finally { retryingId.value = '' }
}
</script>

<style scoped>
.operations-page { max-width: 1400px; margin: 0 auto; }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; }
.summary-strip { display: flex; gap: 32px; padding: 14px 18px; margin-bottom: 16px; border: 1px solid #e2e8f0; background: #fff; }
.summary-item { display: flex; flex-direction: column; gap: 2px; }
.summary-item span { color: var(--text-secondary); font-size: 12px; }
.summary-item strong { color: var(--text-primary); font-size: 15px; }
.danger-text { color: var(--color-danger) !important; }
.toolbar { display: flex; gap: 10px; margin-bottom: 12px; }
.data-table { width: 100%; }
.error-text { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-secondary); }
.mono { font-family: var(--font-mono); font-size: 12px; }
.detail-json { max-height: 520px; overflow: auto; padding: 16px; margin: 0; background: #f6f8fa; border-radius: 4px; font-size: 12px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
.el-pagination { justify-content: center; margin-top: 16px; }
</style>
