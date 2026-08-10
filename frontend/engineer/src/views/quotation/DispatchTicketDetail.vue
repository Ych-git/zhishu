<template>
  <div class="dispatch-ticket-detail" v-loading="loading">
    <template v-if="ticket">
      <!-- 顶部导航 -->
      <div class="page-header">
        <el-button :icon="ArrowLeft" text @click="$router.back()">返回</el-button>
      </div>

      <!-- 工单概况 -->
      <el-card shadow="hover" class="section-card">
        <template #header><strong>工单概况</strong></template>
        <div class="ticket-title-row">
          <h2>{{ ticket.title }}</h2>
          <div class="ticket-tags">
            <PriorityTag :priority="ticket.priority" />
            <TicketStatusTag :status="ticket.status" />
          </div>
        </div>
        <el-descriptions :column="2" border style="margin-top:16px">
          <el-descriptions-item label="工单号">#{{ ticket.id?.slice(0, 8) }}</el-descriptions-item>
          <el-descriptions-item label="分类">{{ ticket.category || '—' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ ticket.created_at?.replace('T',' ').slice(0,19) }}</el-descriptions-item>
          <el-descriptions-item label="故障描述" :span="3">{{ ticket.description }}</el-descriptions-item>
        </el-descriptions>
      </el-card>

      <!-- AI 诊断分析 -->
      <el-card shadow="hover" class="section-card">
        <template #header>
          <div class="card-header-row">
            <strong>AI 诊断分析</strong>
            <el-button v-if="!aiResult && !aiLoading" type="primary" plain size="small" @click="runDiagnosis">
              <el-icon><Cpu /></el-icon> 运行诊断
            </el-button>
          </div>
        </template>
        <AIDiagnosisPanel
          :visible="!!aiResult"
          :loading="aiLoading"
          :result="aiResult"
          :degraded="aiDegraded"
        />
        <el-empty v-if="!aiResult && !aiLoading" description="暂无 AI 诊断结果" :image-size="60" />
      </el-card>

      <!-- 附件 -->
      <el-card shadow="hover" class="section-card">
        <template #header><strong>附件 ({{ attachments.length }})</strong></template>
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
          </div>
        </div>
        <el-empty v-else description="暂无附件" :image-size="60" />
      </el-card>

      <!-- 底部返回 -->
      <div class="bottom-actions">
        <el-button size="large" @click="$router.back()">返回列表</el-button>
      </div>
    </template>
    <SkeletonCard v-else :count="3" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, Cpu } from '@element-plus/icons-vue'
import { engineerTicketApi } from '@/api/ticket'
import { engineerAiApi } from '@/api/ai'
import TicketStatusTag from '@/components/business/TicketStatusTag.vue'
import PriorityTag from '@/components/business/PriorityTag.vue'
import AIDiagnosisPanel, { type AIDiagnosisResult } from '@/components/business/AIDiagnosisPanel.vue'
import SkeletonCard from '@/components/business/SkeletonCard.vue'
import httpClient from '@/api/client'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
const BACKEND_BASE = API_BASE.replace(/\/api\/v1$/, '')
const fileUrl = (path: string) => `${BACKEND_BASE}${path}`

const route = useRoute()
const ticketId = route.params.id as string

const loading = ref(false)
const ticket = ref<any>(null)
const attachments = ref<any[]>([])

// AI state
const aiLoading = ref(false)
const aiResult = ref<AIDiagnosisResult | null>(null)
const aiDegraded = ref(false)

onMounted(loadData)

async function loadData() {
  loading.value = true
  try {
    const [tRes, fRes] = await Promise.all([
      engineerTicketApi.detail(ticketId),
      httpClient.get(`/files/by-ticket/${ticketId}`).catch(() => ({ data: [] })),
    ])
    ticket.value = tRes.data
    attachments.value = Array.isArray(fRes.data) ? fRes.data : []

    if (tRes.data?.ai_analysis) {
      aiResult.value = tRes.data.ai_analysis
    }
  } finally {
    loading.value = false
  }
}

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
</script>

<style scoped>
.dispatch-ticket-detail { max-width: 900px; margin: 0 auto; padding: 24px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.header-right { display: flex; gap: 8px; }
.section-card { margin-bottom: 20px; border-radius: 12px; }
.ticket-title-row { display: flex; justify-content: space-between; align-items: flex-start; }
.ticket-title-row h2 { font-size: 20px; font-weight: 700; color: #2d3436; margin: 0; }
.ticket-tags { display: flex; gap: 8px; }
.card-header-row { display: flex; justify-content: space-between; align-items: center; }
.image-grid { display: flex; flex-wrap: wrap; gap: 16px; }
.image-item { text-align: center; }
.image-name { font-size: 12px; color: #636e72; max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-top: 4px; }
.bottom-actions { display: flex; justify-content: center; gap: 16px; margin-top: 24px; padding: 20px 0; }
</style>
