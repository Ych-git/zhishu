<template>
  <el-tag :type="tagType" size="small" :effect="effect">{{ label }}</el-tag>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    status: string
    effect?: 'dark' | 'light' | 'plain'
  }>(),
  {
    effect: 'plain',
  },
)

const STATUS_MAP: Record<string, { label: string; type: string }> = {
  pending: { label: '待支付', type: 'warning' },
  paid: { label: '已支付', type: 'success' },
  cancelled: { label: '已取消', type: 'danger' },
  completed: { label: '已完成', type: 'success' },
}

const tagType = computed(() => STATUS_MAP[props.status]?.type || 'info')
const label = computed(() => STATUS_MAP[props.status]?.label || props.status)
</script>
