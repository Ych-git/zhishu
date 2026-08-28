<template>
  <div class="ticket-detail-page">
    <div class="page-header">
      <el-button :icon="ArrowLeft" text @click="$router.back()">返回</el-button>
    </div>

    <div class="content-card" v-loading="loading">
      <div class="card-body">
        <template v-if="ticket">
          <div class="header-row">
            <h2>{{ ticket.title }}</h2>
            <div class="tags">
              <PriorityTag :priority="ticket.priority" />
              <TicketStatusTag :status="ticket.status" />
            </div>
          </div>

          <el-descriptions :column="3" border style="margin-top:16px">
            <el-descriptions-item label="分类">{{ ticket.category || '—' }}</el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ ticket.created_at?.replace('T',' ').slice(0,19) }}</el-descriptions-item>
            <el-descriptions-item label="受理时间">{{ ticket.accept_time?.replace('T',' ').slice(0,19) || '—' }}</el-descriptions-item>
            <el-descriptions-item label="描述" :span="3">{{ ticket.description }}</el-descriptions-item>
          </el-descriptions>

          <!-- AI 分析 -->
          <AIDiagnosisPanel v-if="ticket.ai_analysis" :visible="true" :result="ticket.ai_analysis" />

          <!-- 报价历史 -->
          <div v-if="quotations.length" class="section">
            <h3>报价记录</h3>
            <el-table :data="quotations" stripe size="small">
              <el-table-column prop="quotation_no" label="报价单号" width="140" />
              <el-table-column label="类型" width="80"><template #default="{row}">{{ row.quotation_type==='main'?'主报价':'追加' }}</template></el-table-column>
              <el-table-column label="金额" width="120"><template #default="{row}"><AmountDisplay :amount="row.total_amount" show-icon /></template></el-table-column>
              <el-table-column label="状态" width="90">
                <template #default="{row}">{{ quotationStatusLabels[row.status] || row.status }}</template>
              </el-table-column>
              <el-table-column prop="created_at" label="时间" width="160"><template #default="{row}">{{ row.created_at?.replace('T',' ').slice(0,16) }}</template></el-table-column>
            </el-table>
          </div>

          <!-- 处理报告 -->
          <div v-if="ticket.report_content" class="section">
            <h3>
              处理报告
              <el-tag v-if="ticket.report_status === 'submitted'" type="success" size="small" style="margin-left:8px">已提交</el-tag>
              <el-tag v-else type="warning" size="small" style="margin-left:8px">草稿</el-tag>
            </h3>
            <div class="report-card">
              <p class="report-content">{{ ticket.report_content }}</p>
            </div>
          </div>

          <!-- 操作审计 -->
          <div v-if="auditLogs.length" class="section">
            <h3>操作审计</h3>
            <el-table :data="auditLogs" stripe size="small">
              <el-table-column prop="action" label="操作" width="100" />
              <el-table-column prop="operator_name" label="操作人" width="100" />
              <el-table-column prop="created_at" label="时间" width="160"><template #default="{row}">{{ row.created_at?.replace('T',' ').slice(0,16) }}</template></el-table-column>
            </el-table>
          </div>

          <!-- AI 工单总结 -->
          <div v-if="ticket.ai_summary && !ticket.ai_summary.degraded" class="section">
            <h3>AI 工单总结</h3>
            <div class="ai-summary-card">
              <div class="ai-summary-header">
                <el-tag
                  :type="ticket.ai_summary.similarity_level === 'high' ? 'success' : ticket.ai_summary.similarity_level === 'medium' ? 'warning' : 'info'"
                  size="small"
                >
                  {{ similarityLevelLabels[ticket.ai_summary.similarity_level] || ticket.ai_summary.similarity_level }}
                </el-tag>
                <span v-if="ticket.ai_summary.suggestion" class="ai-suggestion">{{ ticket.ai_summary.suggestion }}</span>
              </div>
              <template v-if="ticket.ai_summary.summary">
                <el-descriptions :column="2" border size="small">
                  <el-descriptions-item label="故障现象">{{ ticket.ai_summary.summary.fault_phenomenon || '—' }}</el-descriptions-item>
                  <el-descriptions-item label="处理时长">{{ ticket.ai_summary.summary.duration || '—' }}</el-descriptions-item>
                  <el-descriptions-item label="根因">{{ ticket.ai_summary.summary.root_cause || '—' }}</el-descriptions-item>
                  <el-descriptions-item label="解决方案">{{ ticket.ai_summary.summary.solution || '—' }}</el-descriptions-item>
                </el-descriptions>
              </template>
            </div>
          </div>

          <!-- 处理日志 -->
          <div v-if="ticket.logs?.length" class="section">
            <h3>处理日志</h3>
            <TicketTimeline :logs="ticket.logs" />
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
            <el-button v-if="ticket.status==='manual_dispatch'" type="primary" @click="openDispatch">
              <el-icon><Promotion /></el-icon> 派单
            </el-button>
            <template v-for="t in availableTransitions" :key="t.to">
              <el-popconfirm :title="`确认执行「${t.label}」操作？`" @confirm="doTransition(t.to)">
                <template #reference>
                  <el-button :type="t.type">{{ t.label }}</el-button>
                </template>
              </el-popconfirm>
            </template>
            <el-button v-if="ticket.status!=='cancelled'" type="danger" @click="openCloseDialog">
              <el-icon><Close /></el-icon> 关闭工单
            </el-button>
          </div>

          <!-- 关闭工单弹窗 -->
          <el-dialog v-model="showCloseDialog" title="关闭工单" width="420px" @closed="closeReason=''">
            <el-form>
              <el-form-item label="关闭原因" required>
                <el-input v-model="closeReason" type="textarea" :rows="3" placeholder="请输入关闭工单的原因..." maxlength="500" show-word-limit />
              </el-form-item>
            </el-form>
            <template #footer>
              <el-button @click="showCloseDialog = false">取消</el-button>
              <el-button type="danger" :disabled="!closeReason.trim()" :loading="closing" @click="doClose">确认关闭</el-button>
            </template>
          </el-dialog>

          <!-- 派单弹窗 -->
          <el-dialog v-model="showDispatch" title="派单" width="520px" @closed="dispatchTarget=''">
            <!-- 选择工程师 -->
            <el-form label-width="80px" style="margin-top:12px">
              <el-form-item label="工程师">
                <el-select v-model="dispatchTarget" placeholder="选择工程师" filterable style="width:100%">
                  <el-option v-for="e in engineers" :key="e.id" :value="e.id"
                    :label="(e.real_name || e.username) + (e.engineer_profile?.skill_tags ? ' (' + formatSkills(e.engineer_profile.skill_tags) + ')' : '') + ' 负载:' + (e.engineer_profile?.current_load || 0)" />
                </el-select>
                <div v-if="dispatchTarget && selectedEngineer" style="margin-top:8px;padding:8px 12px;background:#f5f7fa;border-radius:4px;font-size:13px">
                  <span>{{ selectedEngineer.real_name || selectedEngineer.username }}</span>
                  <span v-if="selectedEngineer.engineer_profile?.skill_tags" style="margin-left:12px;color:#409eff">
                    技能：{{ formatSkills(selectedEngineer.engineer_profile.skill_tags) }}
                  </span>
                  <span style="margin-left:12px">当前负载：{{ selectedEngineer.engineer_profile?.current_load || 0 }}</span>
                  <span v-if="selectedEngineer.engineer_profile?.rating" style="margin-left:12px">
                    评分：{{ selectedEngineer.engineer_profile.rating }}
                  </span>
                  <span v-if="selectedEngineer.engineer_profile?.total_resolved" style="margin-left:12px">
                    已解决：{{ selectedEngineer.engineer_profile.total_resolved }}
                  </span>
                </div>
              </el-form-item>
              <el-form-item label="服务费">
                <el-input-number v-model="dispatchForm.service_fee" :min="0" :step="10" :precision="2" controls-position="right" style="width:100%" />
                <span style="margin-left:8px;color:#999;font-size:12px">元</span>
              </el-form-item>
              <el-form-item label="维修费">
                <el-input-number v-model="dispatchForm.repair_fee" :min="0" :step="10" :precision="2" controls-position="right" style="width:100%" />
                <span style="margin-left:8px;color:#999;font-size:12px">元</span>
              </el-form-item>
              <el-form-item label="配件费">
                <el-input-number v-model="dispatchForm.parts_fee" :min="0" :step="10" :precision="2" controls-position="right" style="width:100%" />
                <span style="margin-left:8px;color:#999;font-size:12px">元</span>
              </el-form-item>
              <el-form-item label="备注">
                <el-input v-model="dispatchForm.remark" type="textarea" :rows="2" placeholder="报价备注（可选）" maxlength="500" show-word-limit />
              </el-form-item>
            </el-form>
            <template #footer>
              <el-button @click="showDispatch=false">取消</el-button>
              <el-button type="primary" :disabled="!dispatchTarget || dispatchTotal <= 0" @click="doDispatch">确认派单（¥{{ dispatchTotal.toFixed(2) }}）</el-button>
            </template>
          </el-dialog>
        </template>
        <SkeletonCard v-else />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Promotion, Close } from '@element-plus/icons-vue'
import { adminTicketApi } from '@/api/ticket'
import PriorityTag from '@/components/business/PriorityTag.vue'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'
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
const quotationStatusLabels: Record<string, string> = {
  pending: '待确认',
  confirmed: '待支付',
  locked: '已确认',
  rejected: '已驳回',
  expired: '已过期',
}
const similarityLevelLabels: Record<string, string> = {
  high: '高相似度',
  medium: '中相似度',
  low: '新故障',
}
const ticketId = route.params.id as string
const ticket = ref<any>(null)
const quotations = ref<any[]>([])
const attachments = ref<any[]>([])
const auditLogs = ref<any[]>([])
const loading = ref(false)
const showDispatch = ref(false)
const dispatchTarget = ref('')
const dispatchForm = ref({ service_fee: 0, repair_fee: 0, parts_fee: 0, remark: '' })
const dispatchTotal = computed(() => dispatchForm.value.service_fee + dispatchForm.value.repair_fee + dispatchForm.value.parts_fee)
const engineers = ref<any[]>([])
const selectedEngineer = computed(() => engineers.value.find((e: any) => e.id === dispatchTarget.value))

onMounted(loadAll)

async function loadAll() {
  loading.value = true
  try {
    const [tRes, qRes, fRes] = await Promise.all([
      adminTicketApi.detail(ticketId),
      httpClient.get(`/client/quotations/${ticketId}`).catch(() => ({ data: [] })),
      httpClient.get(`/files/by-ticket/${ticketId}`).catch(() => ({ data: [] })),
    ])
    ticket.value = tRes.data
    quotations.value = Array.isArray(qRes.data) ? qRes.data : (qRes.data?.rows || [])
    attachments.value = Array.isArray(fRes.data) ? fRes.data : []
    auditLogs.value = tRes.data.audit_logs || []
  } finally { loading.value = false }
}

async function openDispatch() {
  showDispatch.value = true
  dispatchTarget.value = ''
  dispatchForm.value = { service_fee: 0, repair_fee: 0, parts_fee: 0, remark: '' }
  try { engineers.value = (await httpClient.get('/admin/users?role=engineer')).data?.rows || [] } catch { engineers.value = [] }
}

function formatSkills(tags: string | null): string {
  if (!tags) return ''
  try {
    const arr = JSON.parse(tags)
    return Array.isArray(arr) ? arr.slice(0, 2).join('/') : tags
  } catch { return tags.split(',').slice(0, 2).join('/') }
}
async function doDispatch() {
  await adminTicketApi.manualDispatch(ticketId, {
    engineer_id: dispatchTarget.value,
    service_fee: dispatchForm.value.service_fee * 100,
    repair_fee: dispatchForm.value.repair_fee * 100,
    parts_fee: dispatchForm.value.parts_fee * 100,
    remark: dispatchForm.value.remark,
  })
  ElMessage.success('已派单并定价')
  showDispatch.value = false
  loadAll()
}

const availableTransitions = computed(() => {
  const s = ticket.value?.status
  if (!s) return []
  const map: Record<string, { label: string; to: string; type: string }[]> = {
    quoting: [
      { label: '直接处理', to: 'processing', type: 'primary' },
    ],
    quoted: [
      { label: '直接处理', to: 'processing', type: 'primary' },
      { label: '驳回回退', to: 'quoting', type: 'warning' },
    ],
  }
  return map[s] || []
})

async function doTransition(toStatus: string) {
  await adminTicketApi.transition(ticketId, toStatus)
  ElMessage.success('状态已更新')
  loadAll()
}

const showCloseDialog = ref(false)
const closeReason = ref('')
const closing = ref(false)

function openCloseDialog() {
  closeReason.value = ''
  showCloseDialog.value = true
}

async function doClose() {
  if (!closeReason.value.trim()) return
  closing.value = true
  try {
    await adminTicketApi.close(ticketId, closeReason.value.trim())
    ElMessage.success('工单已关闭')
    showCloseDialog.value = false
    router.push('/ticket/list')
  } finally { closing.value = false }
}
</script>

<style scoped>
.ticket-detail-page { max-width: 1000px; margin: 0 auto; }
.page-header { margin-bottom: 16px; }
.header-row { display: flex; justify-content: space-between; align-items: flex-start; }
.header-row h2 { font-size: 20px; font-weight: 700; color: var(--text-primary); margin: 0; }
.tags { display: flex; gap: 8px; }
.section { margin-top: 24px; }
.section h3 { font-size: 15px; font-weight: 600; color: var(--text-primary); margin: 0 0 12px; }
.actions { display: flex; gap: 10px; margin-top: 24px; }
.image-grid { display: flex; flex-wrap: wrap; gap: 16px; }
.ai-summary-card { background: linear-gradient(135deg, #f8f7ff, #fff); border: 1px solid #e8e7f0; border-radius: 10px; padding: 16px; }
.ai-summary-header { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
.ai-suggestion { font-size: 13px; color: var(--text-secondary); }
.report-card { background: var(--bg-page, #f8f9fa); border-radius: 8px; padding: 16px; }
.report-content { font-size: 14px; color: var(--text-primary); line-height: 1.8; white-space: pre-wrap; margin: 0; }
.image-item { text-align: center; }
.image-name { font-size: 12px; color: #636e72; max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 4px; }
.image-time { font-size: 11px; color: #b0b0b0; }
</style>
