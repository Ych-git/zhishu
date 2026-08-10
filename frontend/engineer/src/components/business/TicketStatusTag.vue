<template>
  <el-tag :type="tagType" size="small">{{ label }}</el-tag>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ status: string }>()

const STATUS_MAP: Record<string, { label: string; type: string }> = {
  pending: { label: '待受理', type: 'info' },
  quoting: { label: '待报价', type: 'warning' },
  quoted: { label: '已报价', type: 'success' },
  paying: { label: '待支付', type: 'warning' },
  manual_dispatch: { label: '待人工派单', type: 'warning' },
  processing: { label: '处理中', type: '' },
  confirming: { label: '待确认', type: 'success' },
  completed: { label: '已完成', type: 'success' },
  cancelled: { label: '已取消', type: 'info' },
}

const tagType = computed(() => STATUS_MAP[props.status]?.type || 'info')
const label = computed(() => STATUS_MAP[props.status]?.label || props.status)
</script>
