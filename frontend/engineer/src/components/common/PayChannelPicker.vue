<template>
  <div class="pay-channel-picker">
    <el-radio-group :model-value="modelValue" @update:model-value="onChange" :disabled="disabled">
      <el-radio-button value="wechat">
        <span class="channel-option">
          <span class="channel-icon wechat-icon">微</span>
          微信支付
        </span>
      </el-radio-button>
      <el-radio-button value="alipay">
        <span class="channel-option">
          <span class="channel-icon alipay-icon">支</span>
          支付宝
        </span>
      </el-radio-button>
    </el-radio-group>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  modelValue: string
  disabled?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

function onChange(value: string) {
  emit('update:modelValue', value)
}
</script>

<style scoped>
.pay-channel-picker {
  display: inline-flex;
}

.channel-option {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.channel-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 600;
  color: #fff;
  line-height: 1;
}

.wechat-icon {
  background: #07c160;
}

.alipay-icon {
  background: #1677ff;
}
</style>
