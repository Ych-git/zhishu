<template>
  <div class="file-uploader">
    <el-upload
      ref="uploadRef"
      :action="uploadUrl"
      :headers="uploadHeaders"
      :accept="accept"
      :limit="limit"
      :on-success="handleSuccess"
      :on-error="handleError"
      :on-exceed="handleExceed"
      :before-upload="beforeUpload"
      :file-list="fileList"
      list-type="text"
      drag
    >
      <el-icon class="upload-icon"><UploadFilled /></el-icon>
      <div class="upload-text">
        <em>点击上传</em> 或拖拽文件到此区域
      </div>
      <template #tip>
        <div class="upload-tip">{{ tip }}</div>
      </template>
    </el-upload>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { UploadFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import type { UploadFile, UploadFiles } from 'element-plus'

const props = withDefaults(defineProps<{
  accept?: string
  limit?: number
  maxSize?: number
  tip?: string
  tokenKey?: string
}>(), {
  accept: '.jpg,.jpeg,.png,.gif,.webp',
  limit: 3,
  maxSize: 50,
  tip: '支持 JPG/PNG/GIF/WebP 故障截图，单文件不超过 50MB',
})

const emit = defineEmits<{
  (e: 'success', file: UploadFile): void
  (e: 'error', file: UploadFile): void
  (e: 'remove', file: UploadFile): void
}>()

const uploadRef = ref()
const fileList = ref<UploadFile[]>([])

const uploadUrl = computed(() =>
  `${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'}/files/upload`
)

const uploadHeaders = computed<Record<string, string>>(() => {
  const key = props.tokenKey || 'ZHISHU_ENGINEER_TOKEN'
  const token = localStorage.getItem(key)
  return { Authorization: `Bearer ${token || ''}` }
})

function beforeUpload(file: File) {
  const maxBytes = (props.maxSize || 50) * 1024 * 1024
  if (file.size > maxBytes) {
    ElMessage.error(`文件 ${file.name} 超过大小限制`)
    return false
  }
  return true
}

function handleSuccess(response: { flag?: boolean; message?: string }, file: UploadFile) {
  if (response.flag !== false) {
    ElMessage.success(`${file.name} 上传成功`)
    emit('success', file)
  } else {
    handleError(new Error(response.message), file)
  }
}

function handleError(_error: Error, file: UploadFile) {
  ElMessage.error(`${file.name} 上传失败`)
  emit('error', file)
}

function handleExceed(_files: UploadFiles) {
  ElMessage.warning(`最多上传 ${props.limit} 个文件`)
}
</script>

<style scoped>
.file-uploader { width: 100%; }
.upload-icon { font-size: 40px; color: var(--color-primary, #6c5ce7); margin-bottom: 8px; }
.upload-text { color: #8c8c8c; font-size: 14px; }
.upload-text em { color: var(--color-primary, #6c5ce7); font-style: normal; }
.upload-tip { color: #b0b0b0; font-size: 12px; margin-top: 4px; }
</style>
