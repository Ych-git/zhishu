<template>
  <div v-if="loading" class="skeleton-wrap">
    <div v-for="n in count" :key="n" class="skeleton-card">
      <div class="sk-block sk-image" />
      <div class="sk-block sk-line w-60" />
      <div class="sk-block sk-line w-40" />
      <div class="sk-block sk-line w-80" />
    </div>
  </div>
  <slot v-else />
</template>

<script setup lang="ts">
withDefaults(defineProps<{
  loading?: boolean
  count?: number
}>(), {
  loading: true,
  count: 3,
})
</script>

<style scoped>
.skeleton-wrap { width: 100%; }
.skeleton-card { padding: 16px; background: #fff; border-radius: 12px; margin-bottom: 12px; box-shadow: 0 2px 8px rgba(0,0,0,.04); }
.sk-block { background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%); background-size: 200% 100%; animation: shimmer 1.5s infinite; border-radius: 6px; margin-top: 10px; height: 14px; }
.sk-image { height: 120px; margin-top: 0; border-radius: 12px; }
.sk-line.w-60 { width: 60%; }
.sk-line.w-40 { width: 40%; }
.sk-line.w-80 { width: 80%; }
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }
</style>
