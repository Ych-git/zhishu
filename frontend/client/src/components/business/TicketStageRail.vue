<template>
  <div class="stage-rail" :class="{ cancelled: status === 'cancelled' }">
    <div v-for="(stage, index) in stages" :key="stage.key" class="stage" :class="stageClass(index)">
      <div class="stage-track"><span class="stage-node"><el-icon v-if="index < activeIndex"><Check /></el-icon><span v-else>{{ index + 1 }}</span></span></div>
      <strong>{{ stage.label }}</strong>
    </div>
    <div v-if="status === 'cancelled'" class="cancelled-note">工单已取消</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Check } from '@element-plus/icons-vue'

const props = defineProps<{ status: string }>()
const stages = [
  { key: 'pending', label: '已提交' },
  { key: 'quoting', label: '待报价' },
  { key: 'quoted', label: '待选价' },
  { key: 'paying', label: '待支付' },
  { key: 'processing', label: '处理中' },
  { key: 'confirming', label: '待验收' },
  { key: 'completed', label: '已完成' },
]
const statusIndex: Record<string, number> = { pending: 0, quoting: 1, manual_dispatch: 1, quoted: 2, paying: 3, processing: 4, confirming: 5, completed: 6, cancelled: 0 }
const activeIndex = computed(() => statusIndex[props.status] ?? 0)
function stageClass(index: number) { return { completed: index < activeIndex.value, active: index === activeIndex.value, pending: index > activeIndex.value } }
</script>

<style scoped>
.stage-rail { position: relative; display: grid; grid-template-columns: repeat(7, minmax(92px, 1fr)); min-width: 720px; padding: 4px 0 2px; }
.stage { position: relative; text-align: center; color: var(--text-hint); }
.stage-track { position: relative; height: 32px; display: flex; align-items: center; justify-content: center; }
.stage-track::before, .stage-track::after { content: ''; position: absolute; top: 15px; width: 50%; height: 2px; background: #dbe3ee; }
.stage-track::before { left: 0; }.stage-track::after { right: 0; }
.stage:first-child .stage-track::before, .stage:last-child .stage-track::after { display: none; }
.stage-node { position: relative; z-index: 1; width: 28px; height: 28px; display: inline-flex; align-items: center; justify-content: center; border: 2px solid #cbd5e1; border-radius: 50%; background: #fff; font-size: 11px; font-weight: 700; }
.stage strong { font-size: 12px; font-weight: 500; }
.stage.completed .stage-node, .stage.active .stage-node { border-color: var(--color-primary); background: var(--color-primary); color: #fff; }
.stage.active .stage-node { box-shadow: 0 0 0 5px rgba(var(--color-primary-rgb), .14); }
.stage.completed .stage-track::before, .stage.completed .stage-track::after, .stage.active .stage-track::before { background: var(--color-primary); }
.stage.completed strong, .stage.active strong { color: var(--text-primary); }
.cancelled-note { position: absolute; right: 0; top: -28px; color: var(--color-danger); font-size: 12px; font-weight: 600; }
.stage-rail.cancelled { opacity: .65; }
@media (max-width: 600px) {
  .stage-rail { grid-template-columns: repeat(7, minmax(36px, 1fr)); min-width: 0; }
  .stage-track { height: 28px; }
  .stage-track::before, .stage-track::after { top: 13px; }
  .stage-node { width: 24px; height: 24px; font-size: 10px; }
  .stage strong { display: block; font-size: 10px; white-space: nowrap; }
}
</style>
