<template>
  <div class="ticket-submit-page">
    <div class="page-header">
      <div><h2>提交报修</h2><p class="subtitle">填写故障现象并上传现场截图</p></div>
    </div>
    <div class="submit-grid">
      <section class="form-panel">
        <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
          <el-form-item label="标题" prop="title">
            <el-input v-model="form.title" maxlength="200" placeholder="简要描述故障现象" />
          </el-form-item>
          <el-form-item label="描述" prop="description">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="6"
              maxlength="5000"
              show-word-limit
              placeholder="详细描述故障现象、出现时间、影响范围等。AI 将自动识别故障类型并评估优先级。"
            />
          </el-form-item>

          <!-- 故障截图（提交后上传，选图即预览） -->
          <el-form-item label="截图">
            <el-upload
              :auto-upload="false"
              :limit="5"
              :accept="'.jpg,.jpeg,.png,.gif,.webp'"
              :on-change="onFileChange"
              :on-remove="onFileRemove"
              :on-exceed="onExceed"
              :file-list="pendingFiles"
              list-type="picture-card"
            >
              <el-icon><Plus /></el-icon>
            </el-upload>
            <div class="upload-tip">支持 JPG/PNG/GIF/WebP，最多 5 张，单张不超过 10MB</div>
          </el-form-item>

          <el-form-item class="form-actions">
            <el-button size="large" @click="$router.back()">取消</el-button>
            <el-button type="primary" size="large" :loading="loading" @click="submit">
              <el-icon><Plus /></el-icon> 提交报修
            </el-button>
          </el-form-item>
        </el-form>
      </section>
      <aside class="ai-panel">
        <div class="ai-panel-title"><el-icon><Cpu /></el-icon><div><strong>AI 初诊</strong><span>等待工单创建</span></div></div>
        <div class="ai-state"><span class="state-dot"></span><strong>自动分析队列</strong><p>工单提交后将生成故障分类、优先级、可能原因和处理建议。</p></div>
        <dl class="analysis-fields">
          <div><dt>故障分类</dt><dd>待分析</dd></div>
          <div><dt>优先级</dt><dd>待评估</dd></div>
          <div><dt>处理建议</dt><dd>待生成</dd></div>
        </dl>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Cpu, Plus } from '@element-plus/icons-vue'
import type { UploadFile, UploadFiles } from 'element-plus'
import { ticketApi } from '@/api/ticket'
import httpClient from '@/api/client'

const router = useRouter()
const loading = ref(false)
const formRef = ref()
const form = reactive({ title: '', description: '' })

const rules = {
  title: [{ required: true, message: '请输入工单标题', trigger: 'blur' }],
  description: [{ required: true, message: '请描述故障详情', trigger: 'blur' }],
}

// 附件暂存
const MAX_SIZE_MB = 10
const pendingFiles = ref<UploadFile[]>([])

function onFileChange(file: UploadFile, files: UploadFiles) {
  // 尺寸校验
  if (file.raw && file.raw.size > MAX_SIZE_MB * 1024 * 1024) {
    ElMessage.warning(`"${file.name}" 超过 ${MAX_SIZE_MB}MB 限制，已跳过`)
    files.splice(files.indexOf(file), 1)
    pendingFiles.value = [...files]
    return
  }
  // 生成临时预览 URL（auto-upload=false 时 el-upload 不会自动生成缩略图）
  if (file.raw) {
    file.url = URL.createObjectURL(file.raw)
  }
  pendingFiles.value = [...files]
}

function onFileRemove(file: UploadFile, files: UploadFiles) {
  if (file.url && file.url.startsWith('blob:')) {
    URL.revokeObjectURL(file.url)
  }
  pendingFiles.value = [...files]
}

function onExceed() {
  ElMessage.warning('最多上传 5 张截图，请先移除已有图片再添加')
}

// 提交：创建工单 → 上传截图（分类和优先级由 AI 自动判定）
async function submit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    const ticketRes = await ticketApi.create({
      title: form.title,
      description: form.description,
    })
    const ticketId = ticketRes.data.id

    const rawFiles = pendingFiles.value.filter(f => f.raw).map(f => f.raw!)
    const uploads = rawFiles.map(file => {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('ticket_id', ticketId)
      return httpClient.post('/files/upload', fd)
    })
    const uploadResults = await Promise.allSettled(uploads)
    const failedUploads = uploadResults.filter(item => item.status === 'rejected').length

    if (failedUploads) ElMessage.warning(`工单已创建，${failedUploads} 个附件上传失败`)
    else ElMessage.success(rawFiles.length ? `工单已提交，已上传 ${rawFiles.length} 张截图` : '工单已提交')
    router.push(`/ticket/detail/${ticketId}`)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.ticket-submit-page { max-width: 1240px; margin: 0 auto; }
.submit-grid { display: grid; grid-template-columns: minmax(0, 2fr) minmax(290px, .8fr); border: 1px solid #dbe3ee; background: #fff; }
.form-panel { padding: 28px 30px 18px; }
.ai-panel { padding: 24px 20px; border-left: 1px solid #dbe3ee; background: #f8fafc; }
.ai-panel-title { display: flex; align-items: center; gap: 10px; padding-bottom: 16px; border-bottom: 1px solid #dbe3ee; }
.ai-panel-title .el-icon { color: var(--color-primary); font-size: 22px; }
.ai-panel-title div { display: flex; flex-direction: column; }
.ai-panel-title strong { font-size: 16px; }
.ai-panel-title span { color: var(--text-secondary); font-size: 12px; }
.ai-state { margin-top: 18px; padding: 16px; border: 1px solid #dbe3ee; background: #fff; }
.ai-state strong { font-size: 13px; }
.ai-state p { margin: 8px 0 0; color: var(--text-secondary); font-size: 12px; line-height: 1.7; }
.state-dot { display: inline-block; width: 8px; height: 8px; margin-right: 8px; border-radius: 50%; background: #94a3b8; }
.analysis-fields { margin: 18px 0 0; }
.analysis-fields div { display: flex; justify-content: space-between; padding: 11px 0; border-bottom: 1px solid #e2e8f0; font-size: 12px; }
.analysis-fields dt { color: var(--text-secondary); }.analysis-fields dd { color: var(--text-primary); }
.form-actions :deep(.el-form-item__content) { justify-content: flex-end; padding-top: 14px; border-top: 1px solid #e2e8f0; }
.upload-tip { color: var(--text-secondary); font-size: 12px; margin-top: 4px; }
@media (max-width: 900px) { .submit-grid { grid-template-columns: 1fr; } .ai-panel { border-left: 0; border-top: 1px solid #dbe3ee; } .form-panel { padding: 20px 16px 10px; } }
</style>
