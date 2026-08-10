<template>
  <el-alert
    v-if="locked"
    :title="displayMessage"
    type="warning"
    :closable="false"
    show-icon
    class="lock-tip"
  >
    <template #default>
      <p v-if="reason" class="lock-reason">{{ reason }}</p>
    </template>
  </el-alert>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    locked: boolean
    reason?: string
    message?: string
  }>(),
  {
    locked: false,
    reason: '',
    message: '',
  },
)

const DEFAULT_MESSAGE = '工单已被锁定，暂不支持此操作'

const displayMessage = computed(() => props.message || DEFAULT_MESSAGE)
</script>

<style scoped>
.lock-tip {
  margin-bottom: 12px;
}

.lock-reason {
  margin: 4px 0 0;
  font-size: 13px;
  color: #e6a23c;
}
</style>
