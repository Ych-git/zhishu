<template>
  <div class="ticket-timeline">
    <div v-if="!logs.length" class="empty-hint">暂无处理日志</div>
    <el-timeline v-else>
      <el-timeline-item
        v-for="log in logs"
        :key="log.id"
        :timestamp="log.created_at?.replace('T', ' ').slice(0, 19)"
        :type="logType(log.action)"
        placement="top"
      >
        <div class="timeline-content">
          <el-tag :type="actionTag(log.action)" size="small" effect="dark" class="action-tag">
            {{ actionLabel(log.action) }}
          </el-tag>
          <span class="operator">{{ log.operator_name || '系统' }}</span>
          <p v-if="log.content" class="log-content">{{ log.content }}</p>
        </div>
      </el-timeline-item>
    </el-timeline>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  logs: Array<{
    id: string; action: string; operator_name?: string
    content: string; created_at: string
  }>
}>()

const ACTION_LABELS: Record<string, string> = {
  created: '创建', accepted: '受理', quoted: '报价',
  processing: '处理',
  submitted: '提交验收', confirmed: '确认完成', rated: '已评价',
  cancelled: '取消', closed: '关闭',
  paid: '支付', dispatched: '派单',
  manual_dispatch: '手动派单', rejected: '已驳回', expired: '已过期',
  locked: '已锁定', approved: '审核通过',
}

function actionLabel(action: string) {
  return ACTION_LABELS[action] || action
}

function actionTag(action: string) {
  const map: Record<string, string> = {
    created: '', accepted: 'success', quoted: 'warning',
    cancelled: 'danger', completed: 'success',
    confirmed: 'success', paid: 'success',
  }
  return map[action] || 'info'
}

function logType(action: string) {
  if (['created', 'accepted', 'confirmed', 'completed', 'paid'].includes(action)) return 'success'
  if (['cancelled', 'closed'].includes(action)) return 'danger'
  if (['quoted'].includes(action)) return 'warning'
  return 'primary'
}
</script>

<style scoped>
.ticket-timeline { padding: 8px 0; }
.empty-hint { text-align: center; color: #b0b0b0; padding: 24px; font-size: 13px; }
.timeline-content { display: flex; align-items: flex-start; gap: 8px; flex-wrap: wrap; }
.action-tag { flex-shrink: 0; }
.operator { font-size: 13px; color: #636e72; }
.log-content { width: 100%; margin: 6px 0 0; padding: 10px 12px; background: #f8f9fc; border-radius: 8px; font-size: 13px; color: #2d3436; line-height: 1.6; }
</style>
