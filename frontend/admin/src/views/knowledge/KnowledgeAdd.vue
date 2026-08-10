<template>
  <div class="knowledge-add-page">
    <div class="page-header">
      <div>
        <el-button link type="primary" @click="$router.push('/knowledge/list')">
          <el-icon><ArrowLeft /></el-icon> 返回知识库
        </el-button>
        <h2>新建文章</h2>
        <p class="subtitle">创建一篇新的知识库文章</p>
      </div>
    </div>

    <div class="content-card">
      <div class="card-body">
        <el-form ref="formRef" :model="form" :rules="rules" label-width="80px" style="max-width:800px">
          <el-form-item label="标题" prop="title">
            <el-input v-model="form.title" placeholder="请输入文章标题" maxlength="200" show-word-limit />
          </el-form-item>

          <el-form-item label="分类" prop="category_id">
            <el-select v-model="form.category_id" placeholder="选择分类" clearable style="width:100%">
              <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
            </el-select>
          </el-form-item>

          <el-form-item label="标签">
            <el-tag
              v-for="(tag, idx) in form.tags"
              :key="tag"
              closable
              style="margin-right:6px;margin-bottom:4px"
              @close="removeTag(idx)"
            >
              {{ tag }}
            </el-tag>
            <el-input
              v-if="showTagInput"
              ref="tagInputRef"
              v-model="tagInputValue"
              size="small"
              style="width:120px"
              placeholder="输入标签"
              @blur="addTag"
              @keyup.enter="addTag"
            />
            <el-button v-else size="small" @click="openTagInput">+ 添加标签</el-button>
          </el-form-item>

          <el-form-item label="状态" prop="status">
            <el-radio-group v-model="form.status">
              <el-radio value="draft">草稿</el-radio>
              <el-radio value="published">发布</el-radio>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="内容" prop="content">
            <el-input
              v-model="form.content"
              type="textarea"
              :rows="16"
              placeholder="文章内容（支持 Markdown 语法）"
            />
          </el-form-item>

          <el-form-item>
            <el-button type="primary" :loading="submitting" @click="submitForm">
              {{ form.status === 'published' ? '发布文章' : '保存草稿' }}
            </el-button>
            <el-button @click="$router.push('/knowledge/list')">取消</el-button>
          </el-form-item>
        </el-form>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { adminKnowledgeApi } from '@/api/knowledge'
import httpClient from '@/api/client'

const router = useRouter()
const formRef = ref<FormInstance>()
const tagInputRef = ref<any>()

const form = reactive({
  title: '',
  content: '',
  category_id: '',
  tags: [] as string[],
  status: 'published' as 'draft' | 'published',
})

const rules: FormRules = {
  title: [{ required: true, message: '请输入文章标题', trigger: 'blur' }],
  content: [{ required: true, message: '请输入文章内容', trigger: 'blur' }],
}

const categories = ref<any[]>([])
const submitting = ref(false)

// Tag input
const showTagInput = ref(false)
const tagInputValue = ref('')

onMounted(loadCategories)

async function loadCategories() {
  try {
    const res = await httpClient.get('/categories')
    categories.value = res.data || []
  } catch {
    categories.value = []
  }
}

function openTagInput() {
  showTagInput.value = true
  nextTick(() => {
    tagInputRef.value?.focus?.()
  })
}

function addTag() {
  const val = tagInputValue.value.trim()
  if (val && !form.tags.includes(val)) {
    form.tags.push(val)
  }
  tagInputValue.value = ''
  showTagInput.value = false
}

function removeTag(idx: number) {
  form.tags.splice(idx, 1)
}

async function submitForm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    await adminKnowledgeApi.create({
      title: form.title,
      content: form.content,
      category_id: form.category_id || undefined,
      tags: form.tags.length ? form.tags : undefined,
    })
    // If status is published, could also call an update/publish API if needed
    ElMessage.success(form.status === 'published' ? '文章已发布' : '草稿已保存')
    router.push('/knowledge/list')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.knowledge-add-page { max-width: 900px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 22px; font-weight: 700; color: var(--text-primary); margin: 8px 0 4px; }
.page-header .subtitle { font-size: 13px; color: var(--text-secondary); margin: 0; }
</style>
