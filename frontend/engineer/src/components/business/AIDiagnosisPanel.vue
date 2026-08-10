<template>
  <el-card v-if="visible" shadow="hover" class="ai-panel">
    <template #header>
      <div class="panel-header">
        <span class="panel-title">
          <el-icon color="#6c5ce7"><Cpu /></el-icon> AI 诊断分析
        </span>
        <el-tag :type="degraded ? 'warning' : 'success'" size="small" effect="plain">
          {{ degraded ? '降级模式' : 'AI 分析' }}
        </el-tag>
      </div>
    </template>

    <div v-if="loading" class="loading-wrap">
      <el-icon class="is-loading" :size="24"><Loading /></el-icon>
      <span>AI 分析中...</span>
    </div>

    <template v-else-if="result">
      <div v-if="result.category" class="result-block">
        <h4>故障分类</h4>
        <div class="category-row">
          <span class="category-text">{{ result.category }}</span>
          <el-tag v-if="result.priority" :type="priorityColor(result.priority)" size="small" effect="dark">
            {{ result.priority }}
          </el-tag>
        </div>
      </div>
      <div v-if="result.possible_causes?.length" class="result-block">
        <h4>可能原因</h4>
        <ul>
          <li v-for="(c, i) in result.possible_causes" :key="i">{{ c }}</li>
        </ul>
      </div>
      <div v-if="result.suggestions?.length" class="result-block">
        <h4>处理建议</h4>
        <ul>
          <li v-for="(s, i) in result.suggestions" :key="i">{{ s }}</li>
        </ul>
      </div>
      <div v-if="result.related_knowledge?.length" class="result-block">
        <h4>关联知识库</h4>
        <div class="knowledge-tags">
          <el-tag v-for="(k, i) in result.related_knowledge" :key="i" size="small" type="info" effect="plain">
            {{ k }}
          </el-tag>
        </div>
      </div>
    </template>

    <div v-else class="empty-hint">暂无 AI 分析结果</div>
  </el-card>
</template>

<script setup lang="ts">
import { Cpu, Loading } from '@element-plus/icons-vue'

/** 匹配后端 DiagnosisOutput schema */
export interface AIDiagnosisResult {
  ticket_id?: string
  category?: string
  priority?: string          // "P1" | "P2" | "P3"
  possible_causes?: string[]
  suggestions?: string[]
  related_knowledge?: string[]
}

defineProps<{
  visible?: boolean
  loading?: boolean
  degraded?: boolean
  result?: AIDiagnosisResult | null
}>()

function priorityColor(p: string): 'danger' | 'warning' | 'info' {
  if (p === 'P1') return 'danger'
  if (p === 'P2') return 'warning'
  return 'info'
}
</script>

<style scoped>
.ai-panel { margin-top: 16px; border-left: 4px solid #6c5ce7; }
.panel-header { display: flex; justify-content: space-between; align-items: center; }
.panel-title { display: flex; align-items: center; gap: 6px; font-weight: 600; }
.result-block { margin-bottom: 14px; }
.result-block h4 { font-size: 14px; font-weight: 600; color: #2d3436; margin-bottom: 6px; }
.result-block p, .result-block li { font-size: 13px; color: #636e72; line-height: 1.7; }
.result-block ul { padding-left: 18px; }
.category-row { display: flex; align-items: center; gap: 10px; }
.category-text { font-size: 13px; color: #636e72; }
.knowledge-tags { display: flex; gap: 6px; flex-wrap: wrap; }
.loading-wrap { display: flex; align-items: center; gap: 8px; padding: 16px 0; color: #8c8c8c; }
.empty-hint { text-align: center; color: #b0b0b0; padding: 16px; font-size: 13px; }
</style>
