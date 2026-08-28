<template>
  <div class="engineer-ticket-detail-page" v-loading="loading">
      <template v-if="ticket">
        <!-- 标题区 -->
        <div class="page-header">
          <div class="header-left">
            <h2 class="ticket-title">{{ ticket.title }}</h2>
            <PriorityTag :priority="ticket.priority" />
            <TicketStatusTag :status="ticket.status" />
            <span class="ticket-no">#{{ ticket.id?.slice(0, 8) }}</span>
          </div>
        </div>

        <!-- 锁定警告 -->
        <el-alert
          v-if="ticket.is_locked"
          title="此工单已被锁定，禁止所有写操作"
          type="error"
          show-icon
          :closable="false"
          style="margin-bottom:20px"
        />

        <div class="stage-shell"><TicketStageRail :status="ticket.status" /></div>
        <div class="detail-grid">
          <main class="detail-main">

        <!-- 工单信息 -->
        <el-card shadow="hover" class="section-card">
          <template #header><strong>工单信息</strong></template>
          <el-descriptions :column="3" border>
            <el-descriptions-item label="分类">{{ ticket.category || '—' }}</el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ ticket.created_at?.replace('T',' ').slice(0,19) }}</el-descriptions-item>
            <el-descriptions-item label="受理时间">{{ ticket.accept_time?.replace('T',' ').slice(0,19) || '—' }}</el-descriptions-item>
            <el-descriptions-item label="描述" :span="3">{{ ticket.description }}</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- 报价管理 -->
        <el-card shadow="hover" class="section-card">
          <template #header>
            <div class="card-header-row">
              <strong>报价管理</strong>
              <el-button v-if="!hasMainQuotation" type="primary" size="small" :disabled="!!ticket.is_locked" @click="showQuotationForm = true">
                <el-icon><Plus /></el-icon> 创建报价
              </el-button>
            </div>
          </template>

          <!-- 报价表单 -->
          <div v-if="showQuotationForm" class="quotation-form">
            <h4>{{ addQuotationMode ? '追加报价' : '主报价' }}</h4>
            <el-form :model="quotationForm" label-width="100px">
              <el-row :gutter="16">
                <el-col :span="8">
                  <el-form-item label="服务费(元)">
                    <el-input-number v-model="quotationForm.serviceYuan" :min="0" :precision="2" controls-position="right" style="width:100%" />
                  </el-form-item>
                </el-col>
                <el-col :span="8">
                  <el-form-item label="维修费(元)">
                    <el-input-number v-model="quotationForm.repairYuan" :min="0" :precision="2" controls-position="right" style="width:100%" />
                  </el-form-item>
                </el-col>
                <el-col :span="8">
                  <el-form-item label="配件费(元)">
                    <el-input-number v-model="quotationForm.partsYuan" :min="0" :precision="2" controls-position="right" style="width:100%" />
                  </el-form-item>
                </el-col>
              </el-row>
              <el-form-item label="备注">
                <el-input v-model="quotationForm.remark" type="textarea" :rows="2" maxlength="500" show-word-limit />
              </el-form-item>
              <el-form-item>
                <el-button type="primary" :loading="quotationSubmitting" :disabled="!quotationForm.serviceYuan && !quotationForm.repairYuan && !quotationForm.partsYuan" @click="submitQuotation">提交报价</el-button>
                <el-button @click="showQuotationForm = false; addQuotationMode = false">取消</el-button>
              </el-form-item>
            </el-form>
          </div>

          <!-- 报价历史 -->
          <el-table v-if="quotations.length" :data="quotations" stripe size="small" style="margin-top:12px">
            <el-table-column prop="quotation_no" label="报价单号" width="140" />
            <el-table-column prop="quotation_type" label="类型" width="80">
              <template #default="{row}">{{ row.quotation_type === 'main' ? '主报价' : '追加' }}</template>
            </el-table-column>
            <el-table-column label="金额" width="140">
              <template #default="{row}"><AmountDisplay :amount="row.total_amount" show-icon /></template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{row}">
                <el-tag :type="row.status==='locked'?'success':row.status==='confirmed'?'':row.status==='rejected'||row.status==='expired'?'danger':'warning'" size="small">
                  {{ quotationStatusLabels[row.status] || row.status }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="创建时间" width="160">
              <template #default="{row}">{{ row.created_at?.replace('T',' ').slice(0,16) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="140">
              <template #default="{row}">
                <el-button v-if="row.quotation_type==='main' && (row.status==='confirmed'||row.status==='locked') && ticket.status==='processing'" size="small" type="warning" :disabled="!!ticket.is_locked" @click="startAdditional(row)">
                  追加报价
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <EmptyState v-else title="暂无报价" description="请先创建报价单" />
        </el-card>

        <!-- 处理报告（仅 processing 状态可编辑） -->
        <el-card v-if="ticket.status === 'processing' || ticket.report_content" shadow="hover" class="section-card">
          <template #header>
            <div class="card-header-row">
              <strong>处理报告</strong>
              <el-tag v-if="ticket.report_status === 'submitted'" type="success" size="small">已提交</el-tag>
              <el-tag v-else-if="ticket.report_content" type="warning" size="small">草稿</el-tag>
            </div>
          </template>
          <el-input
            v-model="reportContent"
            type="textarea"
            :rows="10"
            placeholder="填写处理报告：故障原因、排查过程、解决方案..."
            :disabled="ticket.status !== 'processing' || ticket.report_status === 'submitted'"
            maxlength="5000"
            show-word-limit
          />
          <div class="action-row" v-if="ticket.report_status !== 'submitted' && ticket.status === 'processing'">
            <el-button :disabled="!reportContent.trim()" @click="saveReport" :loading="reportSaving">
              <el-icon><FolderOpened /></el-icon> 保存草稿
            </el-button>
            <el-button type="primary" :disabled="!reportContent.trim()" @click="submitReport" :loading="reportSubmitting">
              <el-icon><CircleCheck /></el-icon> 提交报告
            </el-button>
          </div>
        </el-card>

        <el-card v-if="ticket.status === 'processing'" shadow="never" class="section-card">
          <template #header><strong>添加处理日志</strong></template>
          <el-input v-model="logContent" type="textarea" :rows="4" maxlength="2000" show-word-limit placeholder="记录本次检查、处理过程和结果" :disabled="!!ticket.is_locked" />
          <div class="action-row"><el-button type="primary" :disabled="!logContent.trim() || !!ticket.is_locked" @click="addLog">提交日志</el-button></div>
        </el-card>

        <!-- 处理日志时间线 -->
        <el-card v-if="logs.length" shadow="hover" class="section-card">
          <template #header><strong>处理日志</strong></template>
          <TicketTimeline :logs="logs" />
        </el-card>

        <!-- 附件 -->
        <el-card shadow="hover" class="section-card">
          <template #header><strong>附件 ({{ attachments.length }})</strong></template>
          <!-- 已有附件画廊 -->
          <div v-if="attachments.length" class="image-grid">
            <div v-for="(file, idx) in attachments" :key="file.id" class="image-item">
              <el-image
                :src="fileUrl(file.oss_url)"
                :preview-src-list="attachments.map(f => fileUrl(f.oss_url))"
                :initial-index="idx"
                fit="cover"
                style="width:120px;height:120px;border-radius:8px"
              />
              <div class="image-name" :title="file.file_name">{{ file.file_name }}</div>
              <div class="image-time">{{ file.created_at?.replace('T',' ').slice(0,16) }}</div>
            </div>
          </div>
        </el-card>
          </main>
          <aside class="ai-sidebar">
            <div class="assistant-heading"><el-icon><Cpu /></el-icon><div><strong>智能知识助手</strong><span>基于当前工单提供辅助判断</span></div></div>
            <AIDiagnosisPanel :visible="!!aiResult" :loading="aiLoading" :result="aiResult" :degraded="aiDegraded" />
            <div v-if="!aiResult && !aiLoading" class="assistant-empty"><p>当前工单还没有可用的 AI 初诊结果。</p><el-button type="primary" plain @click="runDiagnosis">运行 AI 诊断</el-button></div>
            <el-button class="knowledge-link" @click="router.push('/knowledge')">打开知识检索与 RAG 问答</el-button>
          </aside>
        </div>
      </template>
      <SkeletonCard v-else :count="2" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CircleCheck, Plus, Cpu, Edit, FolderOpened } from '@element-plus/icons-vue'
import { engineerTicketApi } from '@/api/ticket'
import { engineerQuotationApi, type QuotationBrief } from '@/api/quotation'
import { engineerAiApi } from '@/api/ai'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'
import PriorityTag from '@/components/business/PriorityTag.vue'
import AIDiagnosisPanel, { type AIDiagnosisResult } from '@/components/business/AIDiagnosisPanel.vue'
import AmountDisplay from '@/components/business/AmountDisplay.vue'
import TicketTimeline from '@/components/business/TicketTimeline.vue'
import TicketStageRail from '@/components/business/TicketStageRail.vue'
import EmptyState from '@/components/business/EmptyState.vue'
import SkeletonCard from '@/components/business/SkeletonCard.vue'
import httpClient from '@/api/client'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
const BACKEND_BASE = API_BASE.replace(/\/api\/v1$/, '')
const fileUrl = (path: string) => `${BACKEND_BASE}${path}`

const route = useRoute()
const router = useRouter()
const ticketId = route.params.id as string

// 获取当前用户 ID
const currentUserId = (() => {
  try {
    const token = localStorage.getItem('ZHISHU_ENGINEER_TOKEN')
    if (token) {
      const payload = JSON.parse(atob(token.split('.')[1]))
      return payload.sub || payload.user_id || ''
    }
  } catch {}
  return ''
})()

const loading = ref(false)
const ticket = ref<any>(null)
const logs = ref<any[]>([])
const attachments = ref<any[]>([])
const quotations = ref<QuotationBrief[]>([])
const quotationStatusLabels: Record<string, string> = {
  pending: '待确认',
  confirmed: '待支付',
  locked: '已确认',
  rejected: '已驳回',
  expired: '已过期',
}

// 是否已有主报价（仅检查当前工程师的报价，存在即隐藏"创建报价"按钮，只允许追加）
const hasMainQuotation = computed(() => quotations.value.some(q => q.quotation_type === 'main' && q.creator_id === currentUserId))

// AI state
const aiLoading = ref(false)
const aiResult = ref<AIDiagnosisResult | null>(null)
const aiDegraded = ref(false)

// 报价表单 state
const showQuotationForm = ref(false)
const addQuotationMode = ref(false)
const quotationSubmitting = ref(false)
const parentQuotationId = ref<string | null>(null)
const dispatchId = ref<string | null>(null)  // 多方报价派发记录 ID
const quotationForm = reactive({ serviceYuan: 0, repairYuan: 0, partsYuan: 0, remark: '' })

// 报告 state
const reportContent = ref('')
const reportSaving = ref(false)
const reportSubmitting = ref(false)

// 操作 state
const logContent = ref('')

onMounted(loadAll)

async function loadAll() {
  loading.value = true
  try {
    const [tRes, qRes, fRes] = await Promise.all([
      engineerTicketApi.detail(ticketId),
      httpClient.get(`/client/quotations/${ticketId}`).catch(() => ({ data: { rows: [] } })),
      httpClient.get(`/files/by-ticket/${ticketId}`).catch(() => ({ data: [] })),
    ])
    ticket.value = tRes.data
    reportContent.value = tRes.data?.report_content || ''
    logs.value = tRes.data.logs || []
    const allQuotations = qRes.data?.rows || qRes.data || []
    quotations.value = allQuotations.filter((q: any) => q.status !== 'rejected' && q.status !== 'expired')
    attachments.value = Array.isArray(fRes.data) ? fRes.data : []

    // 自动加载已有 AI 分析结果
    if (tRes.data?.ai_analysis) {
      aiResult.value = tRes.data.ai_analysis
    }

    // 查询该工单的派发记录，获取 dispatch_id（多方报价模式）
    try {
      const dRes = await engineerQuotationApi.getDispatches()
      const list = dRes.data || []
      const match = list.find((d: { ticket_id: string; status: string }) =>
        d.ticket_id === ticketId && d.status === 'pending'
      )
      dispatchId.value = match?.dispatch_id || null
    } catch { dispatchId.value = null }
  } finally {
    loading.value = false
  }
}

// AI 诊断
async function runDiagnosis() {
  aiLoading.value = true
  try {
    const r = await engineerAiApi.diagnosis({
      ticket_id: ticketId,
      title: ticket.value?.title || '',
      description: ticket.value?.description || '',
    })
    if (r.data?.degraded) aiDegraded.value = true
    aiResult.value = r.data
  } catch {
    aiDegraded.value = true
  } finally {
    aiLoading.value = false
  }
}

// 报价
function startAdditional(parent: QuotationBrief) {
  addQuotationMode.value = true
  parentQuotationId.value = parent.id
  quotationForm.serviceYuan = 0
  quotationForm.repairYuan = 0
  quotationForm.partsYuan = 0
  quotationForm.remark = ''
  showQuotationForm.value = true
}

async function submitQuotation() {
  quotationSubmitting.value = true
  try {
    const data = {
      ticket_id: ticketId,
      service_fee: Math.round(quotationForm.serviceYuan * 100),
      repair_fee: Math.round(quotationForm.repairYuan * 100),
      parts_fee: Math.round(quotationForm.partsYuan * 100),
      remark: quotationForm.remark || undefined,
      dispatch_id: dispatchId.value || undefined,
    }
    if (addQuotationMode.value && parentQuotationId.value) {
      const { dispatch_id: _dispatchId, ...quotationData } = data
      await engineerQuotationApi.createAdditional({ ...quotationData, parent_quotation_id: parentQuotationId.value })
    } else {
      await engineerQuotationApi.create(data)
    }
    ElMessage.success('报价已提交')
    showQuotationForm.value = false
    addQuotationMode.value = false
    parentQuotationId.value = null
    await loadAll()
  } finally {
    quotationSubmitting.value = false
  }
}

// 处理报告
async function saveReport() {
  reportSaving.value = true
  try {
    await httpClient.put(`/engineer/tickets/${ticketId}/report`, { content: reportContent.value, action: 'save' })
    ElMessage.success('报告已保存草稿')
    await loadAll()
  } finally { reportSaving.value = false }
}
async function submitReport() {
  if (!reportContent.value.trim()) return
  try {
    await ElMessageBox.confirm('提交后报告将不可修改，确认提交？', '提交报告', { type: 'warning' })
  } catch { return }
  reportSubmitting.value = true
  try {
    await httpClient.put(`/engineer/tickets/${ticketId}/report`, { content: reportContent.value, action: 'submit' })
    ElMessage.success('报告已提交')
    await loadAll()
  } finally { reportSubmitting.value = false }
}

// 处理日志（保留兼容）
async function addLog() {
  if (!logContent.value.trim()) return
  await engineerTicketApi.process(ticketId, { content: logContent.value.trim() })
  ElMessage.success('日志已提交')
  logContent.value = ''
  await loadAll()
}


</script>

<style scoped>
.engineer-ticket-detail-page { max-width: 1360px; margin: 0 auto; }
.page-header { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 20px; }
.header-left { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.ticket-title { font-size: 22px; font-weight: 700; color: #2d3436; margin: 0; }
.ticket-no { font-size: 12px; color: #b0b0b0; }
.stage-shell { margin-bottom: 18px; padding: 18px 12px 12px; overflow-x: auto; border: 1px solid #dbe3ee; background: #fff; }
.detail-grid { display: grid; grid-template-columns: minmax(0, 2.1fr) minmax(300px, .8fr); gap: 18px; align-items: start; }
.detail-main { min-width: 0; }
.section-card { margin-bottom: 18px; border-radius: 4px; }
.card-header-row { display: flex; justify-content: space-between; align-items: center; }
.quotation-form { background: #f8f9fc; padding: 20px; border-radius: 12px; margin-bottom: 12px; }
.quotation-form h4 { margin: 0 0 16px; font-size: 15px; color: #2d3436; }
.action-row { display: flex; gap: 8px; margin-top: 12px; }
.image-grid { display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 12px; }
.image-item { text-align: center; }
.image-name { font-size: 12px; color: #636e72; max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 4px; }
.image-time { font-size: 11px; color: #b0b0b0; }
.ai-sidebar { position: sticky; top: 0; min-height: 520px; padding: 18px; border: 1px solid #dbe3ee; background: #f8fafc; }
.assistant-heading { display: flex; align-items: center; gap: 10px; padding-bottom: 14px; border-bottom: 1px solid #dbe3ee; }
.assistant-heading > .el-icon { color: var(--color-primary); font-size: 22px; }.assistant-heading div { display: flex; flex-direction: column; }.assistant-heading strong { font-size: 15px; }.assistant-heading span { color: var(--text-secondary); font-size: 11px; }
.assistant-empty { padding: 28px 8px; text-align: center; }.assistant-empty p { margin-bottom: 14px; color: var(--text-secondary); font-size: 12px; }.knowledge-link { width: 100%; margin-top: 14px; }
@media (max-width: 1020px) { .detail-grid { grid-template-columns: 1fr; }.ai-sidebar { position: static; } }
</style>
