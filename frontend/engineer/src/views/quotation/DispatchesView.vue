<template>
  <div class="page-container">
    <div class="page-header">
      <h2>待报价工单</h2>
      <p class="subtitle">系统派发给您的工单，请在时限内提交报价</p>
    </div>

    <div class="content-card">
      <el-table :data="dispatches" stripe v-loading="loading" size="small">
        <el-table-column label="工单" min-width="200">
          <template #default="{ row }">
            <el-button link type="primary" @click="$router.push(`/dispatch/ticket/${row.ticket_id}`)">
              {{ row.ticket_title || row.ticket_id?.slice(0, 8) }}
            </el-button>
            <p class="ticket-desc">{{ row.ticket_description?.slice(0, 60) }}{{ row.ticket_description?.length > 60 ? '...' : '' }}</p>
          </template>
        </el-table-column>
        <el-table-column prop="ticket_category" label="分类" width="140" />
        <el-table-column label="优先级" width="80">
          <template #default="{ row }">
            <el-tag :type="priorityType(row.ticket_priority)" size="small">{{ row.ticket_priority }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="报价截止" width="170">
          <template #default="{ row }">
            <span v-if="row.expire_time" :style="{ color: isExpiring(row.expire_time) ? '#ff4d4f' : '' }">
              {{ formatTime(row.expire_time) }}
            </span>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="$router.push(`/dispatch/ticket/${row.ticket_id}`)">
              详情
            </el-button>
            <el-button v-if="row.status === 'pending'" size="small" type="primary" @click="openQuoteDialog(row)">
              报价
            </el-button>
            <span v-else class="text-hint">{{ statusLabel(row.status) }}</span>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="!dispatches.length && !loading" class="empty-state">
        <div class="empty-icon"><el-icon :size="48"><Document /></el-icon></div>
        <h3>暂无待报价工单</h3>
        <p>当前没有需要您报价的工单</p>
      </div>
    </div>

    <!-- 报价弹窗 -->
    <el-dialog v-model="quoteDialogVisible" title="提交报价" width="520px" :close-on-click-modal="false">
      <div v-if="currentDispatch" class="quote-ticket-info">
        <p><strong>工单：</strong>{{ currentDispatch.ticket_title }}</p>
        <p><strong>分类：</strong>{{ currentDispatch.ticket_category || '—' }}</p>
      </div>
      <el-form :model="quoteForm" label-width="100px" style="margin-top:16px">
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="服务费(元)">
              <el-input-number v-model="quoteForm.serviceYuan" :min="0" :precision="2" controls-position="right" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="维修费(元)">
              <el-input-number v-model="quoteForm.repairYuan" :min="0" :precision="2" controls-position="right" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="配件费(元)">
              <el-input-number v-model="quoteForm.partsYuan" :min="0" :precision="2" controls-position="right" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="合计金额">
          <span class="total-amount">¥{{ totalYuan }}</span>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="quoteForm.remark" type="textarea" :rows="3" maxlength="500" show-word-limit placeholder="报价说明（选填）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="quoteDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="quoteSubmitting" :disabled="totalAmount <= 0" @click="submitQuote">
          提交报价
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Document } from '@element-plus/icons-vue'
import httpClient from '@/api/client'
import { engineerQuotationApi } from '@/api/quotation'

interface DispatchItem {
  dispatch_id: string
  ticket_id: string
  ticket_title: string
  ticket_description: string
  ticket_category: string
  ticket_priority: string
  status: string
  expire_time: string | null
  quotation_id: string | null
  created_at: string | null
}

const dispatches = ref<DispatchItem[]>([])
const loading = ref(false)

// 报价弹窗
const quoteDialogVisible = ref(false)
const quoteSubmitting = ref(false)
const currentDispatch = ref<DispatchItem | null>(null)
const quoteForm = reactive({ serviceYuan: 0, repairYuan: 0, partsYuan: 0, remark: '' })

const totalAmount = computed(() => Math.round((quoteForm.serviceYuan + quoteForm.repairYuan + quoteForm.partsYuan) * 100))
const totalYuan = computed(() => (quoteForm.serviceYuan + quoteForm.repairYuan + quoteForm.partsYuan).toFixed(2))

const STATUS_MAP: Record<string, string> = {
  pending: '待报价', quoted: '已报价', accepted: '已选中', rejected: '未选中', timeout: '已超时',
}
const STATUS_TYPE: Record<string, string> = {
  pending: 'warning', quoted: 'success', accepted: '', rejected: 'info', timeout: 'danger',
}

function statusLabel(s: string) { return STATUS_MAP[s] || s }
function statusType(s: string) { return STATUS_TYPE[s] || 'info' }
function priorityType(p: string) { return p === 'P1' ? 'danger' : p === 'P2' ? 'warning' : 'info' }
function formatTime(t: string) { return t.replace('T', ' ').slice(0, 16) }
function isExpiring(t: string) {
  if (!t) return false
  return new Date(t).getTime() - Date.now() < 3600000
}

onMounted(loadData)

async function loadData() {
  loading.value = true
  try {
    const res = await httpClient.get('/engineer/dispatches')
    dispatches.value = res.data || []
  } finally {
    loading.value = false
  }
}

function openQuoteDialog(row: DispatchItem) {
  currentDispatch.value = row
  quoteForm.serviceYuan = 0
  quoteForm.repairYuan = 0
  quoteForm.partsYuan = 0
  quoteForm.remark = ''
  quoteDialogVisible.value = true
}

async function submitQuote() {
  if (!currentDispatch.value) return
  quoteSubmitting.value = true
  try {
    await engineerQuotationApi.create({
      ticket_id: currentDispatch.value.ticket_id,
      service_fee: Math.round(quoteForm.serviceYuan * 100),
      repair_fee: Math.round(quoteForm.repairYuan * 100),
      parts_fee: Math.round(quoteForm.partsYuan * 100),
      remark: quoteForm.remark || undefined,
      dispatch_id: currentDispatch.value.dispatch_id,
    })
    ElMessage.success('报价已提交')
    quoteDialogVisible.value = false
    await loadData()
  } finally {
    quoteSubmitting.value = false
  }
}
</script>

<style scoped>
.page-container { max-width: 1300px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 16px; }
.page-header h2 { font-size: 20px; font-weight: 700; color: #2d3436; margin: 0; }
.page-header .subtitle { font-size: 13px; color: var(--text-secondary, #8c8c8c); margin-top: 4px; }
.ticket-desc { margin: 4px 0 0; font-size: 12px; color: #8c8c8c; }
.empty-state { text-align: center; padding: 48px 0; }
.empty-icon { font-size: 48px; margin-bottom: 12px; }
.empty-state h3 { font-size: 16px; color: #2d3436; margin: 0 0 8px; }
.empty-state p { font-size: 13px; color: #8c8c8c; margin: 0; }
.text-hint { color: #8c8c8c; font-size: 13px; }
.quote-ticket-info { background: #f8f9fc; padding: 12px 16px; border-radius: 8px; }
.quote-ticket-info p { margin: 4px 0; font-size: 14px; color: #2d3436; }
.total-amount { font-size: 20px; font-weight: 700; color: #e6a23c; }
</style>
