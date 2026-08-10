<template>
  <div class="empty-state">
    <div class="empty-icon">
      <slot name="icon">
        <el-icon :size="48" color="#d0d0d0"><FolderOpened /></el-icon>
      </slot>
    </div>
    <h4 class="empty-title">{{ title }}</h4>
    <p v-if="description" class="empty-desc">{{ description }}</p>
    <slot name="action" />
  </div>
</template>

<script setup lang="ts">
import { FolderOpened } from '@element-plus/icons-vue'

withDefaults(defineProps<{
  title?: string
  description?: string
}>(), {
  title: '暂无数据',
  description: '',
})
</script>

<style scoped>
.empty-state { text-align: center; padding: 48px 24px; }
.empty-icon { margin-bottom: 16px; }
.empty-title { font-size: 15px; color: #8c8c8c; margin: 0 0 8px; font-weight: 500; }
.empty-desc { font-size: 13px; color: #b0b0b0; margin: 0 0 16px; }
</style>
