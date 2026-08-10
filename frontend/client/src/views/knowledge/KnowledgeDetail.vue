<template>
  <div class="knowledge-detail-page">
    <div class="page-header">
      <div>
        <el-button :icon="ArrowLeft" text @click="$router.back()">返回</el-button>
        <h2 v-if="!loading" style="margin-top:12px">{{ article.title }}</h2>
      </div>
    </div>

    <!-- 加载中 -->
    <div v-if="loading" class="loading-state">
      <el-icon class="is-loading" :size="32"><Loading /></el-icon>
      <p>加载中...</p>
    </div>

    <!-- 错误 -->
    <div v-else-if="error" class="empty-state">
      <div class="empty-icon">😵</div>
      <h3>{{ error }}</h3>
      <el-button @click="$router.back()">返回</el-button>
    </div>

    <!-- 文章内容 -->
    <template v-else>
      <div class="content-card">
        <div class="card-body">
          <!-- 元信息 -->
          <div class="article-meta">
            <span class="meta-item">
              <el-icon :size="14"><User /></el-icon>
              {{ article.author_id?.slice(0, 8) }}...
            </span>
            <span class="meta-item">
              <el-icon :size="14"><Clock /></el-icon>
              {{ article.created_at?.replace('T', ' ').slice(0, 16) }}
            </span>
            <span v-if="article.updated_at" class="meta-item">
              <el-icon :size="14"><Edit /></el-icon>
              更新于 {{ article.updated_at.replace('T', ' ').slice(0, 16) }}
            </span>
            <span class="meta-item">
              <el-icon :size="14"><View /></el-icon>
              {{ article.view_count || 0 }} 次浏览
            </span>
          </div>

          <!-- 标签 -->
          <div v-if="article.tags?.length" class="article-tags">
            <el-tag
              v-for="tag in article.tags"
              :key="tag"
              size="small"
              effect="plain"
            >
              {{ tag }}
            </el-tag>
          </div>

          <!-- 正文 -->
          <div class="article-content" v-html="renderedContent"></div>
        </div>
      </div>

    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, Loading, User, Clock, Edit, View } from '@element-plus/icons-vue'
import { marked } from 'marked'
import httpClient from '@/api/client'

interface ArticleDetail {
  id: string
  title: string
  category_id: string | null
  content: string
  tags: string[] | null
  source_ticket_id: string | null
  author_id: string
  status: number
  view_count: number
  created_at: string
  updated_at: string | null
}

const route = useRoute()
const article = ref<ArticleDetail>({
  id: '',
  title: '',
  category_id: null,
  content: '',
  tags: null,
  source_ticket_id: null,
  author_id: '',
  status: 0,
  view_count: 0,
  created_at: '',
  updated_at: null,
})
const loading = ref(true)
const error = ref('')

const renderedContent = computed(() => {
  const c = article.value.content
  if (!c) return '<p style="color:#b0b0b0">暂无内容</p>'
  return marked(c, { breaks: true }) as string
})

onMounted(async () => {
  const id = route.params.id as string
  if (!id) {
    error.value = '缺少文章 ID'
    loading.value = false
    return
  }
  try {
    const r = await httpClient.get(`/knowledge/${id}`)
    article.value = r.data
  } catch {
    error.value = '文章加载失败'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.knowledge-detail-page {
  max-width: 900px;
  margin: 0 auto;
}

.loading-state {
  text-align: center;
  padding: 60px 0;
  color: #8c8c8c;
}

.article-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 13px;
  color: var(--text-secondary, #636e72);
  margin-bottom: 14px;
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
  margin-bottom: 20px;
}

.article-content {
  font-size: 15px;
  line-height: 1.8;
  color: var(--text-primary, #2d3436);
  word-break: break-word;
}

.article-content :deep(img) {
  max-width: 100%;
  border-radius: 8px;
  margin: 12px 0;
}

.article-content :deep(pre) {
  background: var(--bg-page, #f8f9fa);
  border-radius: 8px;
  padding: 16px;
  overflow-x: auto;
  font-size: 13px;
  line-height: 1.6;
}

.article-content :deep(code) {
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
  font-size: 13px;
}

.article-content :deep(p) {
  margin: 0 0 14px;
}

.article-content :deep(h1),
.article-content :deep(h2),
.article-content :deep(h3) {
  margin: 24px 0 12px;
  color: #2d3436;
}

.article-content :deep(blockquote) {
  border-left: 3px solid var(--color-primary, #6c5ce7);
  padding-left: 16px;
  color: #636e72;
  margin: 16px 0;
}
.article-content :deep(ul),
.article-content :deep(ol) {
  padding-left: 20px;
  margin: 0 0 14px;
}
.article-content :deep(li) {
  margin-bottom: 4px;
}
.article-content :deep(table) {
  border-collapse: collapse;
  width: 100%;
  margin: 12px 0;
}
.article-content :deep(th),
.article-content :deep(td) {
  border: 1px solid #dfe6e9;
  padding: 6px 12px;
  text-align: left;
}
.article-content :deep(th) {
  background: #f5f6fa;
  font-weight: 600;
}
.article-content :deep(hr) {
  border: none;
  border-top: 1px solid #dfe6e9;
  margin: 20px 0;
}

.section-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary, #2d3436);
  margin: 0 0 12px;
}
</style>
