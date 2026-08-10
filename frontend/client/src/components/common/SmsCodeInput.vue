<template>
  <div class="sms-code-row">
    <el-input
      :model-value="modelValue"
      :placeholder="placeholder"
      :maxlength="6"
      :disabled="disabled"
      class="code-input"
      @input="onInput"
      @keyup.enter="$emit('enter')"
    />
    <el-button
      :type="sent ? 'default' : 'primary'"
      :disabled="disabled || countdown > 0"
      :loading="sending"
      class="send-btn"
      @click="handleSend"
    >
      {{ countdown > 0 ? `${countdown}s后重发` : (sent ? '重新发送' : '发送验证码') }}
    </el-button>
  </div>
</template>

<script setup lang="ts">
import { ref, onBeforeUnmount } from 'vue'
import { authApi } from '@/api/auth'
import { ElMessage } from 'element-plus'

const props = defineProps<{
  modelValue: string
  phone: string
  scene: 'login' | 'register'
  disabled?: boolean
  placeholder?: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  enter: []
}>()

const sending = ref(false)
const sent = ref(false)
const countdown = ref(0)
let timer: ReturnType<typeof setInterval> | null = null

function onInput(val: string) {
  // only allow digits
  const digits = val.replace(/\D/g, '').slice(0, 6)
  emit('update:modelValue', digits)
}

function startCountdown() {
  countdown.value = 60
  timer = setInterval(() => {
    countdown.value--
    if (countdown.value <= 0) {
      if (timer) clearInterval(timer)
      timer = null
    }
  }, 1000)
}

async function handleSend() {
  if (!props.phone || props.phone.length !== 11) {
    ElMessage.warning('请先输入正确的手机号')
    return
  }
  sending.value = true
  try {
    await authApi.sendSms({ phone_number: props.phone, scene: props.scene })
    sent.value = true
    startCountdown()
    ElMessage.success('验证码已发送')
  } catch {
    // handled by interceptor
  } finally {
    sending.value = false
  }
}

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.sms-code-row {
  display: flex;
  gap: 10px;
  width: 100%;
}
.code-input {
  flex: 1;
}
.send-btn {
  flex-shrink: 0;
  min-width: 106px;
}
</style>
