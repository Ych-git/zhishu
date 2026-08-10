<template>
  <span v-if="amount !== null && amount !== undefined">
    <template v-if="showIcon">¥</template>{{ fmt }}
  </span>
  <span v-else class="na">—</span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ amount: number | null; showIcon?: boolean }>()

const fmt = computed(() => {
  if (props.amount === null || props.amount === undefined) return '—'
  return (props.amount / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
})
</script>

<style scoped>
.na { color: #b0b0b0; }
</style>
