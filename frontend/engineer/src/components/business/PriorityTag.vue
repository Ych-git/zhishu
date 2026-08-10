<template>
  <el-tag :type="tagType" size="small" effect="dark">{{ priority }}</el-tag>
</template>

<script setup lang="ts">
import { computed } from 'vue'
const props = defineProps<{ priority: string }>()
const tagType = computed(() => ({ P1: 'danger', P2: 'warning', P3: '' }[props.priority] || 'info'))
</script>
