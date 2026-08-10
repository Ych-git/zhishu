<template>
  <div class="shared-timeline">
    <div v-if="!items.length" class="timeline-empty">{{ emptyText }}</div>
    <el-timeline v-else>
      <el-timeline-item
        v-for="(item, index) in items"
        :key="index"
        :timestamp="item.time"
        :type="item.type || 'primary'"
        :color="item.color"
        :hollow="item.hollow"
        placement="top"
      >
        <div class="timeline-item-header">
          <strong class="timeline-item-title">{{ item.title }}</strong>
        </div>
        <p v-if="item.content" class="timeline-item-content">{{ item.content }}</p>
        <slot name="extra" :item="item" :index="index" />
      </el-timeline-item>
    </el-timeline>
  </div>
</template>

<script setup lang="ts">
export interface TimelineItem {
  time: string
  title: string
  content?: string
  type?: 'primary' | 'success' | 'warning' | 'danger' | 'info'
  color?: string
  hollow?: boolean
}

withDefaults(
  defineProps<{
    items: TimelineItem[]
    emptyText?: string
  }>(),
  {
    items: () => [],
    emptyText: '暂无记录',
  },
)
</script>

<style scoped>
.shared-timeline {
  padding: 8px 0;
}

.timeline-empty {
  text-align: center;
  color: #b0b0b0;
  padding: 24px;
  font-size: 13px;
}

.timeline-item-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.timeline-item-title {
  font-size: 14px;
  color: #303133;
}

.timeline-item-content {
  margin: 4px 0 0;
  padding: 8px 12px;
  background: #f8f9fc;
  border-radius: 6px;
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
