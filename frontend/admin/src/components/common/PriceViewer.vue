<template>
  <span v-if="amount !== null && amount !== undefined" class="price-viewer">
    <template v-if="showSymbol">&yen;</template>{{ formatted }}
  </span>
  <span v-else class="price-na">—</span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    /** Amount in fen (分) */
    amount: number | null
    /** Show ￥ symbol prefix */
    showSymbol?: boolean
  }>(),
  {
    amount: null,
    showSymbol: true,
  },
)

const formatted = computed(() => {
  if (props.amount === null || props.amount === undefined) return '—'
  return (props.amount / 100).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
})
</script>

<style scoped>
.price-viewer {
  font-variant-numeric: tabular-nums;
}

.price-na {
  color: #b0b0b0;
}
</style>
