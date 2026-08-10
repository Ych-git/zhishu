<template>
  <div class="knowledge-page">
    <div class="page-header">
      <h2>知识库</h2>
      <p class="subtitle">搜索历史案例与故障解决方案，或向 AI 提问</p>
    </div>

    <el-tabs v-model="activeTab" class="mode-tabs">
      <!-- ========== Tab 1: 知识库检索 ========== -->
      <el-tab-pane label="知识库检索" name="search">
        <div class="search-bar animate-in">
          <el-input v-model="query" placeholder="输入关键词搜索..." size="large" clearable @keyup.enter="doSearch">
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>
          <el-select v-model="categoryFilter" placeholder="全部分类" clearable size="large" style="width:180px;margin-left:8px">
            <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
          <el-button type="primary" size="large" @click="doSearch" :loading="loading" style="margin-left:8px">搜索</el-button>
        </div>

        <div class="content-card animate-in animate-in-delay-1" style="margin-top:16px">
          <div class="card-header">
            <span class="card-title">{{ query ? '搜索结果' : '推荐文章' }}</span>
            <span class="card-count">共 {{ total }} 篇</span>
          </div>
          <div class="card-body" v-loading="loading">
            <div v-if="!articles.length" class="empty-state">
              <div class="empty-icon">📚</div>
              <h3>{{ query ? '未找到相关文章' : '暂无文章' }}</h3>
              <p>{{ query ? '换个关键词试试' : '知识库正在建设中' }}</p>
            </div>

            <div v-for="a in articles" :key="a.id" class="article-card" @click="viewDetail(a.id)">
              <h4>{{ a.title }}</h4>
              <div class="article-tags">
                <el-tag v-for="t in (a.tags || [])" :key="t" size="small" type="info">{{ t }}</el-tag>
              </div>
              <div class="article-meta">
                <span>👁 {{ a.view_count || 0 }} 次浏览</span>
                <span>{{ a.created_at?.replace('T',' ').slice(0,10) }}</span>
              </div>
            </div>

            <el-pagination
              v-if="total > size"
              v-model:current-page="page"
              :page-size="size"
              :total="total"
              layout="prev, pager, next"
              style="margin-top:16px;justify-content:center"
              @current-change="loadData"
            />
          </div>
        </div>
      </el-tab-pane>

      <!-- ========== Tab 2: AI 智能问答 ========== -->
      <el-tab-pane label="AI 智能问答" name="ai">
        <div class="search-bar animate-in">
          <el-input v-model="aiQuery" placeholder="输入故障现象或问题，让 AI 帮你分析..." size="large" clearable @keyup.enter="askAI">
            <template #prefix><el-icon color="#6c5ce7"><Cpu /></el-icon></template>
          </el-input>
          <el-button type="primary" size="large" @click="askAI" :loading="aiLoading" style="margin-left:8px">
            <el-icon><Promotion /></el-icon> 提问
          </el-button>
        </div>

        <div v-if="aiLoading" class="ai-loading">
          <el-icon class="is-loading" :size="28"><Loading /></el-icon>
          <span>AI 分析中，正在检索知识库...</span>
        </div>

        <div v-else-if="aiResult" class="content-card animate-in" style="margin-top:16px">
          <div class="card-header">
            <span class="card-title">🔍 {{ aiResult.query }}</span>
            <el-tag v-if="aiResult.degraded" type="warning" size="small">降级模式</el-tag>
          </div>
          <div class="card-body">
            <!-- 解决方案步骤 -->
            <div v-if="aiResult.solution?.length" class="ai-block">
              <h4>解决方案</h4>
              <div class="solution-steps">
                <div v-for="(step, i) in aiResult.solution" :key="i" class="solution-step">
                  <span class="step-index">{{ i + 1 }}</span>
                  <span class="step-text">{{ step }}</span>
                </div>
              </div>
            </div>

            <!-- 参考来源 -->
            <div v-if="aiResult.references?.length" class="ai-block">
              <h4>参考来源</h4>
              <div class="references">
                <div v-for="(ref, i) in aiResult.references" :key="i" class="ref-item">
                  <el-tag size="small" :type="ref.type === '历史工单' ? 'warning' : 'info'">
                    {{ ref.type }}
                  </el-tag>
                  <span class="ref-title">{{ ref.title }}</span>
                </div>
              </div>
            </div>

            <!-- 提示 -->
            <div v-if="aiResult.tips" class="ai-block">
              <h4>注意事项</h4>
              <el-alert :title="aiResult.tips" type="info" :closable="false" show-icon />
            </div>
          </div>
        </div>

        <div v-else class="ai-hint content-card" style="margin-top:16px">
          <div class="empty-state">
            <div class="empty-icon">🤖</div>
            <h3>AI 智能问答</h3>
            <p>输入故障现象或技术问题，AI 会检索知识库并生成分步解决方案</p>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 文章详情弹窗（共用） -->
    <el-dialog v-model="showDetail" :title="detailArticle?.title" width="700px" top="5vh">
      <div v-if="detailArticle" class="article-detail">
        <div class="article-tags" style="margin-bottom:12px">
          <el-tag v-for="t in (detailArticle.tags || [])" :key="t" size="small">{{ t }}</el-tag>
        </div>
        <div class="article-content" v-html="renderContent(detailArticle.content)" />
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Search, Cpu, Promotion, Loading } from '@element-plus/icons-vue'
import { marked } from 'marked'
import { knowledgeApi } from '@/api/knowledge'
import { engineerAiApi } from '@/api/ai'

const activeTab = ref('search')

// ---- 知识库检索 ----
const query = ref('')
const categoryFilter = ref<string | null>(null)
const categories = ref<any[]>([])
const articles = ref<any[]>([])
const loading = ref(false)
const page = ref(1)
const size = ref(20)
const total = ref(0)

const showDetail = ref(false)
const detailArticle = ref<any>(null)

// ---- AI 问答 ----
const aiQuery = ref('')
const aiLoading = ref(false)
const aiResult = ref<any>(null)

onMounted(async () => {
  try {
    const res = await knowledgeApi.categories()
    categories.value = res.data || []
  } catch {}
  loadData()
})

async function doSearch() {
  page.value = 1
  loadData()
}

async function loadData() {
  loading.value = true
  try {
    const res = query.value
      ? await knowledgeApi.search(query.value, categoryFilter.value || undefined)
      : await knowledgeApi.list({ category_id: categoryFilter.value || undefined, page: page.value, size: size.value })
    articles.value = res.data?.rows || []
    total.value = res.data?.total || 0
  } finally { loading.value = false }
}

async function viewDetail(id: string) {
  try {
    const res = await knowledgeApi.detail(id)
    detailArticle.value = res.data
    showDetail.value = true
  } catch {}
}

function renderContent(content?: string): string {
  if (!content) return ''
  return marked(content, { breaks: true }) as string
}

// ---- AI 问答 ----
async function askAI() {
  if (!aiQuery.value.trim()) return
  aiLoading.value = true
  aiResult.value = null
  try {
    const r = await engineerAiApi.ragQuery({ query: aiQuery.value.trim() })
    aiResult.value = r.data
  } catch {
    aiResult.value = { query: aiQuery.value, degraded: true, solution: [], references: [], tips: 'AI 服务暂时不可用，请稍后重试' }
  } finally {
    aiLoading.value = false
  }
}
</script>

<style scoped>
.knowledge-page { max-width: 1100px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 16px; }
.page-header h2 { font-size: 22px; font-weight: 700; color: #2d3436; margin: 0; }
.subtitle { font-size: 13px; color: #b2bec3; margin: 4px 0 0; }
.mode-tabs { margin-top: 8px; }
.search-bar { display: flex; }

/* AI 问答 */
.ai-loading { display: flex; align-items: center; gap: 10px; justify-content: center; padding: 48px 0; color: #6c5ce7; font-size: 15px; }
.ai-block { margin-bottom: 20px; }
.ai-block h4 { font-size: 15px; font-weight: 600; color: #2d3436; margin-bottom: 10px; }
.solution-steps { display: flex; flex-direction: column; gap: 10px; }
.solution-step { display: flex; align-items: flex-start; gap: 10px; }
.step-index {
  width: 24px; height: 24px; border-radius: 50%; background: linear-gradient(135deg, #6c5ce7, #a29bfe);
  color: #fff; font-size: 12px; font-weight: 700; display: flex; align-items: center; justify-content: center;
  flex-shrink: 0; margin-top: 1px;
}
.step-text { font-size: 14px; color: #2d3436; line-height: 1.7; }
.references { display: flex; flex-direction: column; gap: 8px; }
.ref-item { display: flex; align-items: center; gap: 8px; }
.ref-title { font-size: 13px; color: #636e72; }
.ai-hint { border: 2px dashed #e0e0e0; border-radius: 12px; }

/* 文章列表 */
.article-card {
  padding: 14px 16px; border-bottom: 1px solid #f0f0f0; cursor: pointer;
  transition: background .15s;
}
.article-card:hover { background: #f8f9fa; }
.article-card h4 { font-size: 14px; font-weight: 600; color: #2d3436; margin: 0 0 8px; }
.article-tags { display: flex; gap: 6px; margin-bottom: 6px; }
.article-meta { display: flex; gap: 16px; font-size: 12px; color: #b2bec3; }
.article-content { font-size: 14px; line-height: 1.8; color: #2d3436; }
.article-content :deep(h1),.article-content :deep(h2),.article-content :deep(h3) { margin: 16px 0 8px; }
.article-content :deep(h1) { font-size: 20px; }
.article-content :deep(h2) { font-size: 17px; }
.article-content :deep(h3) { font-size: 15px; }
.article-content :deep(p) { margin: 0 0 10px; }
.article-content :deep(ul),.article-content :deep(ol) { padding-left: 20px; margin: 0 0 10px; }
.article-content :deep(li) { margin-bottom: 4px; }
.article-content :deep(code) { background: #f0f0f0; padding: 2px 6px; border-radius: 3px; font-size: 13px; }
.article-content :deep(pre) { background: #2d3436; color: #dfe6e9; padding: 12px 16px; border-radius: 6px; overflow-x: auto; font-size: 13px; line-height: 1.6; }
.article-content :deep(pre code) { background: none; padding: 0; color: inherit; }
.article-content :deep(blockquote) { border-left: 3px solid #a29bfe; padding-left: 14px; margin: 10px 0; color: #636e72; }
.article-content :deep(table) { border-collapse: collapse; width: 100%; margin: 10px 0; }
.article-content :deep(th),.article-content :deep(td) { border: 1px solid #dfe6e9; padding: 6px 12px; text-align: left; }
.article-content :deep(th) { background: #f5f6fa; font-weight: 600; }
</style>
