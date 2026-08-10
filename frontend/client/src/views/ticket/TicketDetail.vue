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
            <h3>服务报价</h3>
            <el-table :data="quotations" stripe size="small">
              <el-table-column label="服务费" width="100">
                <template #default="{row}"><AmountDisplay :amount="row.service_fee" /></template>
              </el-table-column>
              <el-table-column label="维修费" width="100">
                <template #default="{row}"><AmountDisplay :amount="row.repair_fee" /></template>
              </el-table-column>
              <el-table-column label="配件费" width="100">
                <template #default="{row}"><AmountDisplay :amount="row.parts_fee" /></template>
              </el-table-column>
              <el-table-column label="合计" width="100">
                <template #default="{row}"><AmountDisplay :amount="row.total_amount" show-icon /></template>
              </el-table-column>
              <el-table-column label="状态" width="90">
                <template #default="{row}">
                  <el-tag :type="row.status==='locked'?'success':row.status==='confirmed'?'':row.status==='rejected'||row.status==='expired'?'danger':'warning'" size="small">
                    {{ {pending:'待确认',confirmed:'待支付',locked:'已锁定',rejected:'已驳回',expired:'已过期'}[row.status] || row.status }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="操作" width="160">
                <template #default="{row}">
                  <el-button v-if="row.status==='pending' && row.quotation_type==='additional'" size="small" type="primary" @click="confirmAdditional(row)">确认支付</el-button>
                  <el-button v-else-if="row.status==='pending'" size="small" type="primary" @click="selectQuotation(row.id)">选择此报价</el-button>
                </template>
              </el-table-column>
            </el-table>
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
import SkeletonCard from '@/components/business/SkeletonCard.vue'
import httpClient from '@/api/client'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
const BACKEND_BASE = API_BASE.replace(/\/api\/v1$/, '')
const fileUrl = (path: string) => `${BACKEND_BASE}${path}`

const route = useRoute()
const router = useRouter()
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
.section { margin-top: 24px; }
.section h3 { font-size: 16px; font-weight: 600; color: #2d3436; margin: 0 0 12px; }
.report-card { background: var(--bg-page, #f8f9fa); border-radius: 8px; padding: 16px; }
.report-content { font-size: 14px; color: #2d3436; line-height: 1.8; white-space: pre-wrap; margin: 0; }
.actions { display: flex; gap: 10px; margin-top: 24px; }
.image-grid { display: flex; flex-wrap: wrap; gap: 16px; }
.image-item { text-align: center; }
.image-name { font-size: 12px; color: #636e72; max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 4px; }
.image-time { font-size: 11px; color: #b0b0b0; }
</style>
