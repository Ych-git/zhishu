<template>
  <div class="draft-review-page">
    <div class="page-header">
      <div>
        <h2>知识库草稿审核</h2>
        <p class="subtitle">审核 AI 自动生成的工单总结草稿，通过后发布到知识库</p>
      </div>
    </div>

    <div class="content-card">
      <div class="card-body" style="padding:0">
        <el-table :data="drafts" stripe v-loading="loading" highlight-current-row @row-click="preview">
          <el-table-column prop="title" label="标题" min-width="240">
            <template #default="{ row }">
              <div>
                <span>{{ row.title }}</span>
                <el-tag v-if="row.source_ticket_id" size="small" type="info" style="margin-left:8px">
                  来源: #{{ row.source_ticket_id?.slice(0, 8) }}
                </el-tag>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="标签" width="180">
            <template #default="{ row }">
              <template v-if="row.tags?.length">
                <el-tag v-for="t in row.tags" :key="t" size="small" type="info" style="margin:1px">{{ t }}</el-tag>
              </template>
              <span v-else class="text-hint">—</span>
            </template>
          </el-table-column>
          <el-table-column label="内容预览" min-width="200">
            <template #default="{ row }">
              <span class="content-preview">{{ stripMarkdown((row.content || '').slice(0, 200)) }}...</span>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="170">
            <template #default="{ row }">
              {{ row.created_at?.replace('T', ' ').slice(0, 16) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="220" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click.stop="openEdit(row)">编辑</el-button>
              <el-button size="small" type="success" @click.stop="doPublish(row.id)">通过</el-button>
              <el-button size="small" type="danger" @click.stop="doReject(row.id)">驳回</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-if="!drafts.length && !loading" class="empty-state">
          <div class="empty-icon">📝</div>
          <h3>暂无待审核草稿</h3>
          <p>工单完成验收后，AI 会自动生成知识库草稿</p>
        </div>
      </div>

      <div v-if="total > size" class="card-body" style="border-top:1px solid rgba(0,0,0,.04);padding:12px 20px">
        <el-pagination
          v-model:current-page="page"
          :page-size="size"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadDrafts"
          style="justify-content:center"
        />
      </div>
    </div>

    <!-- 预览/编辑弹窗 -->
    <el-dialog
      v-model="editorVisible"
      :title="editingId ? '编辑草稿' : '预览草稿'"
      width="900px"
      :close-on-click-modal="false"
    >
      <el-form label-width="80px">
        <el-form-item label="标题">
          <el-input v-model="editForm.title" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="editForm.category_id" placeholder="选择分类" clearable style="width:100%">
            <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="标签">
          <el-tag v-for="(t, i) in editForm.tags" :key="i" closable style="margin-right:4px;margin-bottom:4px" @close="editForm.tags.splice(i,1)">{{ t }}</el-tag>
          <el-input v-if="showTagInput" ref="tagInputRef" v-model="tagInput" size="small" style="width:100px" @blur="addTag" @keyup.enter="addTag" />
          <el-button v-else size="small" @click="showTagInput = true">+ 添加</el-button>
        </el-form-item>
        <el-form-item label="内容">
          <div style="width:100%">
            <el-radio-group v-model="previewMode" size="small" style="margin-bottom:8px">
              <el-radio-button value="edit">编辑</el-radio-button>
              <el-radio-button value="preview">预览</el-radio-button>
            </el-radio-group>
            <el-input v-if="previewMode==='edit'" v-model="editForm.content" type="textarea" :rows="22" />
            <div v-else class="markdown-preview" v-html="renderMarkdown(editForm.content)" />
          </div>
        </el-form-item>
        <el-form-item v-if="editForm.source_ticket_id" label="来源">
          <el-button link type="primary" size="small" @click="$router.push(`/ticket/detail/${editForm.source_ticket_id}`)">
            查看来源工单 #{{ editForm.source_ticket_id?.slice(0, 8) }}
          </el-button>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editorVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveAndPublish">保存并发布</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import { adminKnowledgeApi } from '@/api/knowledge'
import httpClient from '@/api/client'

function stripMarkdown(text: string): string {
  return text
    .replace(/^#{1,6}\s+/gm, '')       // 标题标记
    .replace(/\*{1,2}(.+?)\*{1,2}/g, '$1') // 粗体/斜体
    .replace(/`{1,3}[^`]*`{1,3}/g, '')  // 代码标记
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1') // 链接
    .replace(/^>\s+/gm, '')             // 引用
    .replace(/^[-*+]\s+/gm, '')          // 无序列表
    .replace(/^\d+\.\s+/gm, '')          // 有序列表
    .replace(/\n+/g, ' ')               // 换行→空格
    .trim()
}

const drafts = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const size = ref(20)
const total = ref(0)
const categories = ref<any[]>([])

const editorVisible = ref(false)
const editingId = ref('')
const saving = ref(false)
const previewMode = ref('preview')
const editForm = reactive({ title: '', content: '', category_id: '', tags: [] as string[], source_ticket_id: '' })

function renderMarkdown(content?: string): string {
  if (!content) return ''
  return marked(content, { breaks: true }) as string
}
const showTagInput = ref(false)
const tagInput = ref('')
const tagInputRef = ref<any>()

onMounted(loadAll)

async function loadAll() {
  await Promise.all([loadDrafts(), loadCategories()])
}

async function loadDrafts() {
  loading.value = true
  try {
    const res = await adminKnowledgeApi.listDrafts({ page: page.value, size: size.value })
    drafts.value = res.data?.rows || []
    total.value = res.data?.total || 0
  } finally { loading.value = false }
}

async function loadCategories() {
  try {
    const res = await httpClient.get('/categories')
    categories.value = res.data || []
  } catch { categories.value = [] }
}

function preview(row: any) {
  editingId.value = row.id
  editForm.title = row.title
  editForm.content = row.content || ''
  editForm.category_id = row.category_id || ''
  editForm.tags = Array.isArray(row.tags) ? [...row.tags] : []
  editForm.source_ticket_id = row.source_ticket_id || ''
  previewMode.value = 'preview'
  editorVisible.value = true
}

function openEdit(row: any) {
  preview(row)
}

function addTag() {
  const val = tagInput.value.trim()
  if (val && !editForm.tags.includes(val)) editForm.tags.push(val)
  tagInput.value = ''
  showTagInput.value = false
}

async function saveAndPublish() {
  saving.value = true
  try {
    // 单次原子调用：修改内容 + 发布
    await adminKnowledgeApi.publishDraft(editingId.value, {
      title: editForm.title,
      content: editForm.content,
      category_id: editForm.category_id || undefined,
      tags: editForm.tags,
    })
    ElMessage.success('草稿已发布')
    editorVisible.value = false
    loadDrafts()
  } finally { saving.value = false }
}

async function doPublish(id: string) {
  try {
    await ElMessageBox.confirm('确认发布此草稿为正式知识库文章？', '发布确认', { type: 'info' })
  } catch { return }
  await adminKnowledgeApi.publishDraft(id)
  ElMessage.success('已发布')
  loadDrafts()
}

async function doReject(id: string) {
  try {
    await ElMessageBox.confirm('确认驳回并删除此草稿？此操作不可撤销。', '驳回确认', { type: 'warning' })
  } catch { return }
  await adminKnowledgeApi.rejectDraft(id)
  ElMessage.success('已驳回')
  loadDrafts()
}
</script>

<style scoped>
.draft-review-page { max-width: 1400px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 16px; }
.page-header h2 { font-size: 20px; font-weight: 700; color: var(--text-primary); margin: 0; }
.page-header .subtitle { font-size: 13px; color: var(--text-secondary); margin-top: 4px; }
.content-preview { color: var(--text-secondary); font-size: 12px; }
.markdown-preview { max-height: 580px; overflow-y: auto; padding: 16px 20px; background: #fafbfc; border-radius: 6px; border: 1px solid #ebeef5; font-size: 14px; line-height: 1.8; color: #2d3436; }
.markdown-preview :deep(h1),.markdown-preview :deep(h2),.markdown-preview :deep(h3) { margin: 16px 0 8px; color: #2d3436; }
.markdown-preview :deep(h1) { font-size: 20px; }
.markdown-preview :deep(h2) { font-size: 17px; }
.markdown-preview :deep(h3) { font-size: 15px; }
.markdown-preview :deep(p) { margin: 0 0 10px; }
.markdown-preview :deep(ul),.markdown-preview :deep(ol) { padding-left: 20px; margin: 0 0 10px; }
.markdown-preview :deep(li) { margin-bottom: 4px; }
.markdown-preview :deep(code) { background: #f0f0f0; padding: 2px 6px; border-radius: 3px; font-size: 13px; }
.markdown-preview :deep(pre) { background: #2d3436; color: #dfe6e9; padding: 12px 16px; border-radius: 6px; overflow-x: auto; font-size: 13px; line-height: 1.6; }
.markdown-preview :deep(pre code) { background: none; padding: 0; color: inherit; }
.markdown-preview :deep(blockquote) { border-left: 3px solid #6c5ce7; padding-left: 14px; margin: 10px 0; color: #636e72; }
.markdown-preview :deep(table) { border-collapse: collapse; width: 100%; margin: 10px 0; }
.markdown-preview :deep(th),.markdown-preview :deep(td) { border: 1px solid #dfe6e9; padding: 6px 12px; text-align: left; }
.markdown-preview :deep(th) { background: #f5f6fa; font-weight: 600; }
</style>
