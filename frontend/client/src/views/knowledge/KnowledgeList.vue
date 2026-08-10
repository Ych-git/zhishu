<template>
  <div class="knowledge-list-page">
    <div class="page-header">
      <div>
        <h2>知识库</h2>
        <p class="subtitle">浏览故障案例与解决方案，自助查找维修知识</p>
      </div>
    </div>

    <!-- 搜索与筛选 -->
    <div class="content-card" style="margin-bottom:16px">
      <div class="card-body">
        <div class="toolbar">
          <el-input
            v-model="keyword"
            placeholder="搜索文章标题..."
            :prefix-icon="Search"
            clearable
            style="width:320px"
            @input="onSearch"
            @clear="onSearchClear"
          />
          <el-select
            v-model="filterCategory"
            placeholder="全部分类"
            clearable
            style="width:180px"
            @change="onFilter"
          >
            <el-option
              v-for="cat in categories"
              :key="cat.id"
              :label="cat.name"
              :value="cat.id"
            />
          </el-select>
        </div>
      </div>
    </div>

    <!-- 文章卡片列表 -->
    <div v-loading="loading" class="article-list">
      <template v-if="articles.length">
        <div
          v-for="article in articles"
          :key="article.id"
          class="article-card content-card"
          @click="$router.push(`/knowledge/detail/${article.id}`)"
        >
          <div class="card-body">
            <div class="article-main">
              <h3 class="article-title">{{ article.title }}</h3>
              <div class="article-meta">
                <span class="meta-item">
                  <el-icon :size="14"><Clock /></el-icon>
                  {{ article.created_at?.slice(0, 10) }}
                </span>
                <span v-if="categoryName(article.category_id)" class="meta-item">
                  <el-icon :size="14"><Folder /></el-icon>
                  {{ categoryName(article.category_id) }}
                </span>
                <span class="meta-item">
                  <el-icon :size="14"><View /></el-icon>
                  {{ article.view_count || 0 }} 次浏览
                </span>
              </div>
              <div v-if="article.tags?.length" class="article-tags">
                <el-tag
                  v-for="tag in article.tags"
                  :key="tag"
                  size="small"
                  type="info"
                  effect="plain"
                >
                  {{ tag }}
                </el-tag>
              </div>
            </div>
            <div class="article-arrow">
              <el-icon :size="16"><ArrowRight /></el-icon>
            </div>
          </div>
        </div>
      </template>

      <div v-if="!articles.length && !loading" class="empty-state">
        <div class="empty-icon">📚</div>
        <h3>暂无文章</h3>
        <p>知识库正在建设中，敬请期待更多内容</p>
      </div>
    </div>

    <div
      v-if="total > pageSize"
      style="margin-top:16px;display:flex;justify-content:center"
    >
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        layout="total, prev, pager, next"
        @current-change="load"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Search, Clock, Folder, View, ArrowRight } from '@element-plus/icons-vue'
import httpClient from '@/api/client'

interface ArticleBrief {
  id: string
  title: string
  category_id: string | null
  tags: string[] | null
  author_id: string
  status: number
  view_count: number
  created_at: string
  updated_at: string | null
}

interface CategoryItem {
  id: string
  name: string
}

const articles = ref<ArticleBrief[]>([])
const categories = ref<CategoryItem[]>([])
const loading = ref(false)
const keyword = ref('')
const filterCategory = ref('')
const currentPage = ref(1)
const total = ref(0)
const pageSize = 20

let searchTimer: ReturnType<typeof setTimeout>

function categoryName(id: string | null) {
  if (!id) return ''
  return categories.value.find((c) => c.id === id)?.name || ''
}

onMounted(() => {
  fetchCategories()
  load()
})

async function fetchCategories() {
  try {
    const r = await httpClient.get('/categories')
    categories.value = r.data || []
  } catch {
    // 分类加载失败不阻塞文章列表
  }
}

async function load() {
  loading.value = true
  try {
    const params: Record<string, string | number> = {
      page: currentPage.value,
      size: pageSize,
    }
    if (filterCategory.value) params.category_id = filterCategory.value

    // 有搜索词时使用 search 端点
    const endpoint = keyword.value ? '/knowledge/search' : '/knowledge'
    if (keyword.value) {
      params.q = keyword.value
      // search 端点 use q, category_id is optional
      if (filterCategory.value) params.category_id = filterCategory.value
    }

    const r = await httpClient.get(endpoint, { params })
    articles.value = r.data?.rows || []
    total.value = r.data?.total || 0
  } finally {
    loading.value = false
  }
}

function onSearch() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    currentPage.value = 1
    load()
  }, 400)
}

function onSearchClear() {
  currentPage.value = 1
  load()
}

function onFilter() {
  currentPage.value = 1
  load()
}
</script>

<style scoped>
.knowledge-list-page {
  max-width: 1200px;
  margin: 0 auto;
}

.toolbar {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.article-list {
  min-height: 200px;
}

.article-card {
  cursor: pointer;
  transition: var(--transition, all 0.2s ease);
  border: 1px solid transparent;
  margin-bottom: 12px;
}

.article-card:hover {
  border-color: var(--color-primary-light, #a29bfe);
  transform: translateY(-2px);
  box-shadow: var(--shadow-card-hover, 0 4px 16px rgba(0, 0, 0, 0.08));
}

.article-card .card-body {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.article-main {
  flex: 1;
  min-width: 0;
}

.article-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary, #2d3436);
  margin: 0 0 10px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.article-meta {
  display: flex;
  gap: 16px;
  font-size: 13px;
  color: var(--text-secondary, #636e72);
  margin-bottom: 8px;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.article-tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.article-arrow {
  color: #b0b0b0;
  flex-shrink: 0;
  margin-left: 16px;
}
</style>
