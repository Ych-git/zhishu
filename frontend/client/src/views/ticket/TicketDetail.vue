<template>
  <div class="ticket-detail-page">
      <div class="page-header">
        <el-button :icon="ArrowLeft" text @click="$router.back()">返回</el-button>
      </div>

      <el-card v-loading="loading" shadow="hover">
        <template v-if="ticket">
          <!-- 标题 + 状态 -->
          <div class="ticket-header">
            <div>
              <h2 class="ticket-title">{{ ticket.title }}</h2>
              <div class="ticket-tags">
                <PriorityTag :priority="ticket.priority" />
                <TicketStatusTag :status="ticket.status" />
                <span class="ticket-no">#{{ ticket.id?.slice(0,8) }}</span>
              </div>
            </div>
          </div>

          <div class="stage-shell"><TicketStageRail :status="ticket.status" /></div>

          <el-descriptions :column="2" border style="margin-top:16px">
            <el-descriptions-item label="分类">{{ ticket.category || '—' }}</el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ ticket.created_at?.replace('T',' ').slice(0,19) }}</el-descriptions-item>
            <el-descriptions-item label="描述" :span="2">{{ ticket.description }}</el-descriptions-item>
          </el-descriptions>

          <!-- AI 分析 -->
          <AIDiagnosisPanel v-if="ticket.ai_analysis || aiResult" :visible="true" :result="aiResult || ticket.ai_analysis" />

          <!-- 处理报告（提交后才显示） -->
          <div v-if="ticket.report_status === 'submitted' && ticket.report_content" class="section">
            <h3>处理报告</h3>
            <div class="report-card">
              <p class="report-content">{{ ticket.report_content }}</p>
            </div>
          </div>

          <!-- 报价 -->
          <div v-if="quotations.length" class="section">
            <div class="section-heading"><div><h3>报价方案</h3><p>确认后将锁定所选方案并生成订单</p></div></div>
            <div class="quotation-grid">
              <article v-for="row in quotations" :key="row.id" class="quotation-card" :class="{ additional: row.quotation_type === 'additional', selected: ['confirmed','locked'].includes(row.status) }">
                <div class="quotation-head">
                  <div><el-tag v-if="row.quotation_type === 'additional'" type="info" size="small">追加报价</el-tag><strong>{{ row.quotation_type === 'additional' ? '维修追加费用' : '服务方案' }}</strong></div>
                  <el-tag :type="row.status==='locked'?'success':row.status==='confirmed'?'':row.status==='rejected'||row.status==='expired'?'danger':'warning'" size="small">{{ quotationStatusLabels[row.status] || row.status }}</el-tag>
                </div>
                <div class="quotation-total"><AmountDisplay :amount="row.total_amount" show-icon /></div>
                <dl class="fee-list"><div><dt>服务费</dt><dd><AmountDisplay :amount="row.service_fee" /></dd></div><div><dt>维修费</dt><dd><AmountDisplay :amount="row.repair_fee" /></dd></div><div><dt>配件费</dt><dd><AmountDisplay :amount="row.parts_fee" /></dd></div></dl>
                <p v-if="row.remark" class="quotation-remark">{{ row.remark }}</p>
                <el-button v-if="row.status==='pending' && row.quotation_type==='additional'" type="primary" class="quotation-action" @click="confirmAdditional(row)">确认追加报价</el-button>
                <el-button v-else-if="row.status==='pending'" type="primary" class="quotation-action" @click="selectQuotation(row.id)">选择此方案</el-button>
              </article>
            </div>
          </div>

          <!-- 处理日志 -->
          <div v-if="logs.length" class="section">
            <h3>处理日志</h3>
            <TicketTimeline :logs="logs" />
          </div>



          <!-- 附件 -->
          <div class="section">
            <h3>附件 ({{ attachments.length }})</h3>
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
            <el-empty v-else description="暂无附件" :image-size="60" />
          </div>

          <!-- 操作按钮 -->
          <div class="actions">
            <el-button v-if="canCancel" type="danger" @click="cancelTicket">
              <el-icon><Close /></el-icon> 取消工单
            </el-button>
            <el-button v-if="ticket.status==='confirming'" type="success" @click="showRating=true">
              <el-icon><CircleCheck /></el-icon> 确认验收
            </el-button>
          </div>

          <!-- 评价弹窗 -->
          <el-dialog v-model="showRating" title="服务评价" width="400px">
            <div style="text-align:center">
              <el-rate v-model="rating" />
              <el-input v-model="ratingComment" placeholder="评价内容（选填）" style="margin-top:12px" maxlength="200" show-word-limit />
            </div>
            <template #footer>
              <el-button type="primary" @click="confirmRate">提交评价</el-button>
            </template>
          </el-dialog>

        </template>
        <SkeletonCard v-else />
      </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Close, CircleCheck } from '@element-plus/icons-vue'
import { ticketApi } from '@/api/ticket'
import { quotationApi } from '@/api/quotation'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'
import PriorityTag from '@/components/business/PriorityTag.vue'
import AIDiagnosisPanel from '@/components/business/AIDiagnosisPanel.vue'
import AmountDisplay from '@/components/business/AmountDisplay.vue'
import TicketTimeline from '@/components/business/TicketTimeline.vue'
import TicketStageRail from '@/components/business/TicketStageRail.vue'
import SkeletonCard from '@/components/business/SkeletonCard.vue'
import httpClient from '@/api/client'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
const BACKEND_BASE = API_BASE.replace(/\/api\/v1$/, '')
const fileUrl = (path: string) => `${BACKEND_BASE}${path}`

const route = useRoute()
const router = useRouter()
const quotationStatusLabels: Record<string, string> = {
  pending: '待确认',
  confirmed: '待支付',
  locked: '已锁定',
  rejected: '已驳回',
  expired: '已过期',
}
const ticketId = route.params.id as string

const ticket = ref<any>(null)
const quotations = ref<any[]>([])
const logs = ref<any[]>([])
const attachments = ref<any[]>([])
const loading = ref(false)
const aiResult = ref<any>(null)

const showRating = ref(false)
const rating = ref(5)
const ratingComment = ref('')
const canCancel = computed(() => ['pending', 'quoting', 'quoted'].includes(ticket.value?.status || ''))
onMounted(loadAll)

async function loadAll() {
  loading.value = true
  try {
    const [tRes, qRes, fRes] = await Promise.all([
      ticketApi.detail(ticketId),
      quotationApi.getByTicket(ticketId).catch(() => ({ data: [] })),
      httpClient.get(`/files/by-ticket/${ticketId}`).catch(() => ({ data: [] })),
    ])
    ticket.value = tRes.data
    logs.value = tRes.data.logs || []
    const allQuotations = Array.isArray(qRes.data) ? qRes.data : (qRes.data?.rows || [])
    quotations.value = allQuotations.filter((q: any) => q.status !== 'rejected' && q.status !== 'expired')
    attachments.value = Array.isArray(fRes.data) ? fRes.data : []
  } finally { loading.value = false }
}

async function selectQuotation(qid: string) {
  try {
    await ElMessageBox.confirm(
      '选择此报价后，其他报价将自动失效，确认继续？',
      '选择报价',
      { confirmButtonText: '确认选择', cancelButtonText: '取消', type: 'warning' }
    )
  } catch { return }
  const r = await quotationApi.select(qid)
  ElMessage.success('已选择报价，订单已生成')
  const orderId = r.data?.order?.id
  if (orderId) {
    router.push(`/payment/${orderId}`)
  } else {
    loadAll()
  }
}

async function confirmAdditional(row: any) {
  const yuan = (row.total_amount / 100).toFixed(2)
  try {
    await ElMessageBox.confirm(
      `追加报价金额 ¥${yuan}，确认后将生成新订单，请完成支付。`,
      '确认追加报价',
      { confirmButtonText: '确认并支付', cancelButtonText: '取消', type: 'info' }
    )
  } catch { return }
  const r = await quotationApi.confirm(row.id)
  ElMessage.success('追加报价已确认')
  const orderId = r.data?.order?.id
  if (orderId) {
    router.push(`/payment/${orderId}`)
  } else {
    loadAll()
  }
}

async function rejectQuotation(qid: string) {
  await quotationApi.reject(qid)
  ElMessage.success('已驳回报价')
  loadAll()
}

async function cancelTicket() {
  await ticketApi.cancel(ticket.value.id)
  ElMessage.success('工单已取消')
  router.push('/ticket/list')
}

async function confirmRate() {
  await ticketApi.confirm(ticket.value.id, { score: rating.value, comment: ratingComment.value })
  ElMessage.success('评价已提交')
  showRating.value = false
  loadAll()
}

</script>

<style scoped>
.ticket-detail-page { max-width: 1100px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 16px; }
.ticket-header { display: flex; justify-content: space-between; align-items: flex-start; }
.ticket-title { font-size: 22px; font-weight: 700; color: #2d3436; margin: 0 0 8px; }
.ticket-tags { display: flex; align-items: center; gap: 8px; }
.ticket-no { font-size: 12px; color: #b0b0b0; }
.stage-shell { margin-top: 18px; padding: 20px 14px 14px; overflow-x: auto; border: 1px solid #dbe3ee; background: #f8fafc; }
.section { margin-top: 24px; }
.section h3 { font-size: 16px; font-weight: 600; color: #2d3436; margin: 0 0 12px; }
.section-heading { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 12px; }
@media (max-width: 600px) {
  .stage-shell { padding: 14px 4px 10px; overflow-x: hidden; }
}
.section-heading h3 { margin-bottom: 2px; }.section-heading p { color: var(--text-secondary); font-size: 12px; }
.quotation-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.quotation-card { padding: 18px; border: 1px solid #dbe3ee; border-radius: 4px; background: #fff; }
.quotation-card.selected { border-color: var(--color-primary); background: #f8fbff; }
.quotation-card.additional { border-left: 3px solid var(--color-warning); }
.quotation-head, .quotation-head > div { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.quotation-head strong { font-size: 14px; }.quotation-total { margin: 18px 0 12px; font-size: 22px; color: var(--color-primary); }
.fee-list div { display: flex; justify-content: space-between; padding: 7px 0; border-bottom: 1px solid #eef2f7; font-size: 12px; }
.fee-list dt { color: var(--text-secondary); }.fee-list dd { color: var(--text-primary); }
.quotation-remark { min-height: 34px; margin: 12px 0 0; color: var(--text-secondary); font-size: 12px; line-height: 1.6; }
.quotation-action { width: 100%; margin-top: 14px; }
.report-card { background: var(--bg-page, #f8f9fa); border-radius: 8px; padding: 16px; }
.report-content { font-size: 14px; color: #2d3436; line-height: 1.8; white-space: pre-wrap; margin: 0; }
.actions { display: flex; gap: 10px; margin-top: 24px; }
.image-grid { display: flex; flex-wrap: wrap; gap: 16px; }
.image-item { text-align: center; }
.image-name { font-size: 12px; color: #636e72; max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 4px; }
.image-time { font-size: 11px; color: #b0b0b0; }
@media (max-width: 800px) { .quotation-grid { grid-template-columns: 1fr; } }
</style>
