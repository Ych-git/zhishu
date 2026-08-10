<template>
  <div class="profile-page">
    <div class="page-header">
      <h2>个人设置</h2>
    </div>

    <el-row :gutter="20">
      <!-- 基本信息卡片 -->
      <el-col :span="12" :xs="24" :md="12">
        <div class="content-card">
          <div class="card-header"><span class="card-title">基本信息</span></div>
          <div class="card-body">
            <el-descriptions :column="1" border>
              <el-descriptions-item label="姓名">{{ userStore.userInfo?.realName || '—' }}</el-descriptions-item>
              <el-descriptions-item label="账号">{{ userStore.userInfo?.username || '—' }}</el-descriptions-item>
              <el-descriptions-item label="角色">服务工程师</el-descriptions-item>
              <el-descriptions-item label="手机">{{ userStore.userInfo?.phone || '—' }}</el-descriptions-item>
              <el-descriptions-item label="邮箱">{{ userStore.userInfo?.email || '—' }}</el-descriptions-item>
            </el-descriptions>
          </div>
        </div>
      </el-col>

      <!-- 工程师档案卡片 -->
      <el-col :span="12" :xs="24" :md="12">
        <div class="content-card">
          <div class="card-header">
            <span class="card-title">工程师档案</span>
            <el-button type="primary" size="small" @click="editMode = !editMode">
              {{ editMode ? '取消' : '编辑' }}
            </el-button>
          </div>
          <div class="card-body" v-loading="profileLoading">
            <!-- 查看模式 -->
            <template v-if="!editMode && profile">
              <el-descriptions :column="1" border>
                <el-descriptions-item label="技能标签">
                  <el-tag v-for="(t, i) in parseSkills(profile.skill_tags)" :key="i" size="small" type="info" style="margin:1px">{{ t }}</el-tag>
                  <span v-if="!profile.skill_tags">—</span>
                </el-descriptions-item>
                <el-descriptions-item label="级别">{{ profile.level || '—' }}</el-descriptions-item>
                <el-descriptions-item label="综合评分">
                  <el-rate :model-value="profile.rating ?? 5.0" disabled show-score size="small" />
                </el-descriptions-item>
                <el-descriptions-item label="当前负载">{{ profile.current_load ?? 0 }} 个工单</el-descriptions-item>
                <el-descriptions-item label="累计解决">{{ profile.total_resolved ?? 0 }} 个</el-descriptions-item>
                <el-descriptions-item label="平均解决时长">
                  {{ formatMinutes(profile.avg_resolve_time) }}
                </el-descriptions-item>
              </el-descriptions>
            </template>

            <!-- 编辑模式 -->
            <template v-else-if="editMode">
              <el-form label-width="100px">
                <el-form-item label="技能标签">
                  <el-input v-model="form.skill_tags" placeholder="逗号分隔，如：Redis,MySQL,Linux" />
                </el-form-item>
                <el-form-item label="级别">
                  <el-select v-model="form.level" style="width:100%">
                    <el-option label="一线" value="一线" />
                    <el-option label="二线" value="二线" />
                    <el-option label="专家" value="专家" />
                  </el-select>
                </el-form-item>
                <el-form-item>
                  <el-button type="primary" :loading="saving" @click="saveProfile">保存</el-button>
                </el-form-item>
              </el-form>
            </template>

            <div v-else class="empty-state">
              <p>暂无工程师档案数据</p>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 绩效统计 -->
    <div class="content-card" style="margin-top:20px">
      <div class="card-header"><span class="card-title">绩效概览</span></div>
      <div class="card-body">
        <el-row :gutter="16">
          <el-col :span="6" :xs="12" v-for="(s, i) in perfStats" :key="i">
            <div class="perf-card" :class="s.color">
              <div class="perf-value">{{ s.value }}</div>
              <div class="perf-label">{{ s.label }}</div>
            </div>
          </el-col>
        </el-row>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/stores/user'
import { engineerProfileApi } from '@/api/profile'

const userStore = useUserStore()

const profile = ref<any>(null)
const profileLoading = ref(false)
const editMode = ref(false)
const saving = ref(false)
const form = reactive({ skill_tags: '', level: '' })

const perfStats = computed(() => [
  { label: '综合评分', value: profile.value?.rating?.toFixed(1) ?? '—', color: 'purple' },
  { label: '累计解决', value: profile.value?.total_resolved ?? '—', color: 'green' },
  { label: '当前负载', value: profile.value?.current_load ?? '—', color: 'blue' },
  { label: '平均时长', value: formatMinutes(profile.value?.avg_resolve_time), color: 'orange' },
])

onMounted(loadProfile)

async function loadProfile() {
  profileLoading.value = true
  try {
    const r = await engineerProfileApi.getMyProfile()
    profile.value = r.data
  } catch {} finally { profileLoading.value = false }
}

async function saveProfile() {
  saving.value = true
  try {
    await engineerProfileApi.updateMyProfile({
      skill_tags: form.skill_tags || undefined,
      level: form.level || undefined,
    })
    ElMessage.success('档案已更新')
    editMode.value = false
    await loadProfile()
  } catch {} finally { saving.value = false }
}

function parseSkills(tags?: string): string[] {
  if (!tags) return []
  try { return JSON.parse(tags) } catch { return tags.split(',').map((s: string) => s.trim()) }
}

function formatMinutes(minutes?: number | null): string {
  if (!minutes || minutes <= 0) return '—'
  if (minutes < 60) return `${minutes}分钟`
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  return m > 0 ? `${h}h${m}m` : `${h}小时`
}
</script>

<style scoped>
.profile-page { max-width: 1000px; margin: 0 auto; padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 20px; font-weight: 700; color: #2d3436; margin: 0; }
.perf-card {
  text-align: center; padding: 20px 12px; border-radius: 12px; background: #f8f9fc;
}
.perf-card.purple .perf-value { color: #6c5ce7; }
.perf-card.green .perf-value { color: #00b894; }
.perf-card.blue .perf-value { color: #0984e3; }
.perf-card.orange .perf-value { color: #e17055; }
.perf-value { font-size: 28px; font-weight: 800; }
.perf-label { font-size: 13px; color: #636e72; margin-top: 4px; }
</style>
