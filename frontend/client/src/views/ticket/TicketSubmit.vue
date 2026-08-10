<template>
  <div class="ticket-submit-page">
      <h2 class="page-title">提交报修工单</h2>

      <el-card shadow="hover">
        <el-form ref="formRef" :model="form" :rules="rules" label-width="80px" style="max-width:720px">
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

          <el-form-item>
            <el-button type="primary" size="large" :loading="loading" @click="submit">
              <el-icon><Plus /></el-icon> 提交工单
            </el-button>
            <span class="submit-hint">提交后 AI 将自动诊断故障类型和优先级</span>
          </el-form-item>
        </el-form>
      </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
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
    for (const file of rawFiles) {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('ticket_id', ticketId)
      await httpClient.post('/files/upload', fd)
    }

    ElMessage.success(rawFiles.length
      ? `工单提交成功，已上传 ${rawFiles.length} 张截图`
      : '工单提交成功')
    router.push('/ticket/list')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.ticket-submit-page { max-width: 1100px; margin: 0 auto; padding: 24px; }
.page-title { font-size: 22px; font-weight: 700; color: #2d3436; margin-bottom: 20px; }
.upload-tip { color: #b0b0b0; font-size: 12px; margin-top: 4px; }
.submit-hint { font-size: 12px; color: #b0b0b0; margin-left: 12px; }
</style>
