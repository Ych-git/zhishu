<template>
  <div class="knowledge-mgmt-page">
    <div class="page-header">
      <div>
        <h2>知识库管理</h2>
        <p class="subtitle">管理知识库文章</p>
      </div>
      <el-button type="primary" @click="openCreate"><el-icon><Plus /></el-icon> 新建文章</el-button>
    </div>

    <div class="filter-bar">
      <el-input v-model="search" placeholder="搜索文章标题..." :prefix-icon="Search" clearable @input="onSearch" />
      <el-select v-model="filterStatus" placeholder="全部状态" clearable @change="onSearch">
        <el-option label="已发布" :value="1" /><el-option label="草稿" :value="0" />
      </el-select>
    </div>
    <div class="content-card">
      <div class="card-body" style="padding:0">
        <el-table :data="articles" stripe v-loading="loading" highlight-current-row>
          <el-table-column prop="title" label="标题" min-width="300" />
          <el-table-column label="分类" width="100"><template #default="{row}">{{ row.category_name || '—' }}</template></el-table-column>
          <el-table-column prop="view_count" label="浏览" width="80" />
          <el-table-column label="发布状态" width="100">
            <template #default="{row}"><el-tag :type="row.status===1?'success':''" size="small">{{ row.status===1?'已发布':'草稿' }}</el-tag></template>
          </el-table-column>
          <el-table-column label="向量索引" min-width="190">
            <template #default="{row}">
              <div class="index-state">
                <el-tag size="small" :type="indexTagType(row.index_status)">{{ indexLabel(row.index_status) }}</el-tag>
                <span v-if="row.indexed_version !== null && row.indexed_version !== undefined">v{{ row.indexed_version }}/v{{ row.current_version || 1 }}</span>
                <el-tooltip v-if="row.index_error" :content="row.index_error" placement="top">
                  <span class="index-error">{{ row.index_error }}</span>
                </el-tooltip>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="160" fixed="right">
            <template #default="{row}">
              <el-button size="small" @click="openEdit(row)">编辑</el-button>
              <el-button size="small" type="danger" @click="doDelete(row.id)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <div v-if="!articles.length && !loading" class="empty-state">
          <div class="empty-icon"><el-icon :size="48"><Collection /></el-icon></div>
          <h3>暂无文章</h3>
        </div>
      </div>
    </div>

    <!-- 新建/编辑弹窗 -->
      <el-dialog v-model="showEditor" :title="editingId ? '编辑文章' : '新建文章'" width="700px">
        <el-form label-width="80px">
          <el-form-item label="标题">
            <el-input v-model="form.title" placeholder="文章标题" />
          </el-form-item>
          <el-form-item label="分类">
            <el-select v-model="form.category_id" placeholder="选择分类" clearable style="width:100%">
              <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="内容">
            <el-input v-model="form.content" type="textarea" :rows="14" placeholder="文章内容（支持 Markdown 语法）" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showEditor=false">取消</el-button>
          <el-button type="primary" @click="saveArticle">{{ editingId ? '保存' : '发布' }}</el-button>
        </template>
      </el-dialog>

  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Collection, Search } from '@element-plus/icons-vue'
import { adminKnowledgeApi } from '@/api/knowledge'
import EmptyState from '@/components/business/EmptyState.vue'
import httpClient from '@/api/client'

const articles = ref<any[]>([])
const categories = ref<any[]>([])
const loading = ref(false)
const showEditor = ref(false)
const editingId = ref<string | null>(null)
const form = reactive({ title: '', content: '', category_id: '' })
const search = ref('')
const filterStatus = ref<number | null>(null)

const indexLabel = (status?: string) => ({ pending: '待索引', queued: '排队中', processing: '索引中', indexed: '已同步', failed: '失败' }[status || 'pending'] || status || '待索引')
const indexTagType = (status?: string) => status === 'indexed' ? 'success' : status === 'failed' ? 'danger' : status === 'processing' ? 'warning' : 'info'

onMounted(loadAll)

function onSearch() { loadAll() }

async function loadAll() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {}
    if (search.value) params.search = search.value
    if (filterStatus.value !== null) params.status = filterStatus.value
    const [aRes, cRes] = await Promise.all([
      httpClient.get('/admin/knowledge', { params }),
      httpClient.get('/categories'),
    ])
    articles.value = aRes.data?.rows || []
    categories.value = cRes.data || []
  } finally { loading.value = false }
}

function openCreate() {
  editingId.value = null
  form.title = ''; form.content = ''; form.category_id = ''
  showEditor.value = true
}

function openEdit(row: any) {
  editingId.value = row.id
  form.title = row.title; form.content = row.content || ''; form.category_id = row.category_id || ''
  showEditor.value = true
}

async function saveArticle() {
  if (!form.title || !form.content) { ElMessage.warning('标题和内容不能为空'); return }
  if (editingId.value) {
    await adminKnowledgeApi.update(editingId.value, { title: form.title, content: form.content, category_id: form.category_id || undefined })
    ElMessage.success('已更新')
  } else {
    await adminKnowledgeApi.create({ title: form.title, content: form.content, category_id: form.category_id || undefined, status: 1 })
    ElMessage.success('已发布')
  }
  showEditor.value = false
  loadAll()
}

async function doDelete(id: string) {
  try { await ElMessageBox.confirm('确定删除此文章？', '确认', { type: 'warning' }) } catch { return }
  await adminKnowledgeApi.delete(id)
  ElMessage.success('已删除')
  loadAll()
}

</script>

<style scoped>
.knowledge-mgmt-page { max-width: 1300px; margin: 0 auto; }
.index-state { display:flex; align-items:center; gap:8px; min-width:0; color:var(--text-secondary); font-size:12px; }
.index-error { max-width:90px; overflow:hidden; color:var(--color-danger); text-overflow:ellipsis; white-space:nowrap; cursor:help; }
</style>
