<template>
  <el-input
    :model-value="yuanDisplay"
    :placeholder="placeholder"
    :disabled="disabled"
    @update:model-value="onYuanChange"
    @blur="formatDisplay"
  >
    <template #prefix>
      <span class="amount-prefix">&yen;</span>
    </template>
  </el-input>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    /** Amount in fen (分) — the canonical value */
    modelValue: number
    placeholder?: string
    disabled?: boolean
  }>(),
  {
    placeholder: '请输入金额',
    disabled: false,
  },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: number): void
}>()

/** Local string representation for the input field */
const localStr = ref('')

/**
 * Re-format: fen → yuan display string (2 decimal places)
 */
function fenToYuanStr(fen: number): string {
  if (fen === 0) return ''
  const yuan = fen / 100
  return yuan.toFixed(2)
}

/**
 * Parse yuan input string → fen integer.
 * Returns NaN when input is invalid.
 */
function yuanStrToFen(str: string): number {
  const trimmed = str.trim()
  if (trimmed === '' || trimmed === '-') return 0
  // Only allow digits and at most one decimal point
  if (!/^\d+(\.\d{0,2})?$/.test(trimmed)) return NaN
  const yuan = parseFloat(trimmed)
  if (Number.isNaN(yuan) || yuan < 0) return NaN
  return Math.round(yuan * 100)
}

const yuanDisplay = computed(() => localStr.value)

function onYuanChange(value: string) {
  // Allow typing: keep raw input for UX
  localStr.value = value

  const fen = yuanStrToFen(value)
  if (!Number.isNaN(fen)) {
    emit('update:modelValue', fen)
  }
  // If NaN, don't emit — user is still typing (e.g. "12.")
}

function formatDisplay() {
  if (localStr.value.trim() === '') {
    emit('update:modelValue', 0)
    localStr.value = ''
    return
  }
  const fen = yuanStrToFen(localStr.value)
  if (Number.isNaN(fen)) {
    // Revert to known-good value
    localStr.value = fenToYuanStr(props.modelValue)
  } else {
    localStr.value = fenToYuanStr(fen)
    emit('update:modelValue', fen)
  }
}

// Sync external modelValue → local display
watch(
  () => props.modelValue,
  (val) => {
    const expected = fenToYuanStr(val)
    if (yuanStrToFen(localStr.value) !== val && localStr.value !== expected) {
      localStr.value = expected
    }
  },
  { immediate: true },
)
</script>

<style scoped>
.amount-prefix {
  font-weight: 600;
  color: #606266;
  user-select: none;
}
</style>
