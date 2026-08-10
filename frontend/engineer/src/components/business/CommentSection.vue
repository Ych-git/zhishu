<template>
  <div class="comment-section">
    <div class="comment-header">
      <strong>评论 ({{ comments.length }})</strong>
    </div>

    <div v-if="!comments.length" class="empty-hint">暂无评论</div>

    <div v-for="c in comments" :key="c.id" class="comment-item">
      <div class="comment-meta">
        <el-avatar :size="28" style="background:#6c5ce7">{{ (c.creator_name || '?')[0] }}</el-avatar>
        <span class="comment-author">{{ c.creator_name || '匿名' }}</span>
        <span class="comment-time">{{ c.created_at?.replace('T', ' ').slice(0, 16) }}</span>
      </div>
      <p class="comment-content">{{ c.content }}</p>
    </div>

    <div v-if="showInput" class="comment-input-area">
      <el-input
        v-model="inputText"
        type="textarea"
        :rows="3"
        placeholder="输入评论内容..."
        maxlength="500"
        show-word-limit
      />
      <el-button type="primary" size="small" :disabled="!inputText.trim()" :loading="sending" @click="submit" style="margin-top:8px">
        发送
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const props = withDefaults(defineProps<{
  comments: Array<{
    id: string; creator_name?: string; content: string; created_at: string
  }>
  showInput?: boolean
}>(), {
  showInput: true,
})

const emit = defineEmits<{
  (e: 'submit', content: string): void
}>()

const inputText = ref('')
const sending = ref(false)

async function submit() {
  if (!inputText.value.trim()) return
  sending.value = true
  try {
    emit('submit', inputText.value.trim())
    inputText.value = ''
  } finally {
    sending.value = false
  }
}
</script>

<style scoped>
.comment-section { padding: 8px 0; }
.comment-header { margin-bottom: 12px; }
.empty-hint { text-align: center; color: #b0b0b0; padding: 16px; font-size: 13px; }
.comment-item { padding: 12px 0; border-bottom: 1px solid #f0f0f0; }
.comment-item:last-child { border-bottom: none; }
.comment-meta { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.comment-author { font-size: 13px; font-weight: 600; color: #2d3436; }
.comment-time { font-size: 12px; color: #b0b0b0; margin-left: auto; }
.comment-content { font-size: 13px; color: #636e72; line-height: 1.6; margin: 0; padding-left: 36px; }
.comment-input-area { margin-top: 16px; }
</style>
