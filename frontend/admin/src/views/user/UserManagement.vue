<template>
  <div class="page-container">
    <div class="page-header">
      <h2>用户管理</h2>
      <el-button type="primary" @click="openCreate">创建用户</el-button>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <el-input v-model="filters.keyword" placeholder="搜索用户名/姓名" clearable style="width:200px" @keyup.enter="loadData" />
      <el-select v-model="filters.role" placeholder="角色" clearable style="width:130px">
        <el-option label="客户" value="customer" /><el-option label="工程师" value="engineer" /><el-option label="管理员" value="admin" />
      </el-select>
      <el-select v-model="filters.status" placeholder="状态" clearable style="width:110px">
        <el-option label="正常" :value="1" /><el-option label="禁用" :value="0" /><el-option label="已删除" :value="2" />
      </el-select>
      <el-button type="primary" @click="loadData">查询</el-button>
    </div>

    <div class="content-card">
      <el-table :data="users" stripe v-loading="loading" size="small">
        <el-table-column prop="username" label="用户名" width="120" />
        <el-table-column prop="real_name" label="姓名" width="120" />
        <el-table-column label="角色" width="80">
          <template #default="{row}"><el-tag size="small" :type="row.role==='admin'?'danger':row.role==='engineer'?'warning':'info'">{{ roleLabel(row.role) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="级别" width="80">
          <template #default="{row}">{{ row.engineer_profile?.level || '—' }}</template>
        </el-table-column>
        <el-table-column label="技能标签" width="140">
          <template #default="{row}">
            <template v-if="row.engineer_profile?.skill_tags">
              <el-tag v-for="(t, i) in parseSkillTags(row.engineer_profile.skill_tags)" :key="i" size="small" type="info" style="margin:1px">{{ t }}</el-tag>
            </template>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="当前负载" width="90">
          <template #default="{row}">
            <template v-if="row.engineer_profile">
              <el-tag :type="row.engineer_profile.current_load > 5 ? 'danger' : row.engineer_profile.current_load > 2 ? 'warning' : 'success'" size="small">
                {{ row.engineer_profile.current_load }}
              </el-tag>
            </template>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="累计解决" width="90">
          <template #default="{row}">{{ row.engineer_profile?.total_resolved ?? '—' }}</template>
        </el-table-column>
        <el-table-column label="平均耗时" width="90">
          <template #default="{row}">
            <template v-if="row.engineer_profile?.avg_resolve_time">
              {{ formatMinutes(row.engineer_profile.avg_resolve_time) }}
            </template>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="评分" width="80">
          <template #default="{row}">
            <template v-if="row.engineer_profile?.rating">
              <el-rate :model-value="row.engineer_profile.rating" disabled show-score size="small" />
            </template>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column prop="phone" label="手机" width="130" />
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column label="状态" width="80">
          <template #default="{row}"><el-tag size="small" :type="row.status===1?'success':'danger'">{{ row.status===1?'正常':'禁用' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{row}">
            <el-button size="small" @click="openEdit(row)">编辑</el-button>
            <el-button size="small" type="warning" @click="openResetPwd(row)">重置密码</el-button>
            <el-button size="small" :type="row.status===1?'danger':'success'" @click="toggleStatus(row)">
              {{ row.status===1 ? '禁用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="total>size" v-model:current-page="page" :page-size="size" :total="total" layout="prev, pager, next" style="margin-top:16px;justify-content:flex-end" @current-change="loadData" />
    </div>

    <!-- 创建/编辑弹窗 -->
    <el-dialog v-model="dialogVisible" :title="isEdit?'编辑用户':'创建用户'" width="480px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="用户名" prop="username"><el-input v-model="form.username" :disabled="isEdit" /></el-form-item>
        <el-form-item label="姓名" prop="real_name"><el-input v-model="form.real_name" /></el-form-item>
        <el-form-item label="密码" prop="password" v-if="!isEdit"><el-input v-model="form.password" type="password" show-password placeholder="至少8位，含大小写字母和数字" /></el-form-item>
        <el-form-item label="角色" prop="role"><el-select v-model="form.role" :disabled="isEdit"><el-option label="客户" value="customer" /><el-option label="工程师" value="engineer" /><el-option label="管理员" value="admin" /></el-select></el-form-item>
        <el-form-item label="手机"><el-input v-model="form.phone" /></el-form-item>
        <el-form-item label="邮箱"><el-input v-model="form.email" /></el-form-item>
        <template v-if="form.role==='engineer'">
          <el-form-item label="技能标签"><el-input v-model="form.skill_tags" placeholder="逗号分隔" /></el-form-item>
          <el-form-item label="级别"><el-select v-model="form.level"><el-option label="一线" value="一线" /><el-option label="二线" value="二线" /><el-option label="专家" value="专家" /></el-select></el-form-item>
          <el-form-item label="评分"><el-rate v-model="form.rating" show-score /></el-form-item>
        </template>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible=false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">确认</el-button>
      </template>
    </el-dialog>

    <!-- 重置密码弹窗 -->
    <el-dialog v-model="resetPwdVisible" title="重置密码" width="400px">
      <el-form ref="resetPwdFormRef" :model="resetPwdForm" :rules="resetPwdRules" label-width="80px">
        <el-form-item label="用户">
          <el-input :model-value="resetPwdForm.username" disabled />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="resetPwdForm.newPassword" type="password" show-password placeholder="至少8位，含大小写字母和数字" />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="resetPwdForm.confirmPassword" type="password" show-password placeholder="再次输入密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resetPwdVisible=false">取消</el-button>
        <el-button type="primary" :loading="resetPwdLoading" @click="submitResetPwd">确认重置</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance } from 'element-plus'
import { adminUserApi } from '@/api/user'

const users = ref<any[]>([])
const loading = ref(false)
const page = ref(1); const size = ref(20); const total = ref(0)
const filters = reactive({ keyword: '', role: '', status: null as number | null })

const dialogVisible = ref(false); const isEdit = ref(false)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({ id: '', username: '', real_name: '', password: '', role: 'customer', phone: '', email: '', skill_tags: '', level: '', rating: 5.0 })
const validatePasswordComplexity = (_rule: any, value: string, callback: any) => {
  if (!value) {
    callback(new Error('请输入密码'))
    return
  }
  if (value.length < 8) {
    callback(new Error('密码至少8位'))
    return
  }
  if (!/[A-Z]/.test(value)) {
    callback(new Error('密码必须包含大写字母'))
    return
  }
  if (!/[a-z]/.test(value)) {
    callback(new Error('密码必须包含小写字母'))
    return
  }
  if (!/[0-9]/.test(value)) {
    callback(new Error('密码必须包含数字'))
    return
  }
  callback()
}

const rules = computed(() => ({
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  real_name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  password: isEdit.value
    ? []
    : [{ required: true, validator: validatePasswordComplexity, trigger: 'blur' }],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
}))

// 重置密码相关
const resetPwdVisible = ref(false)
const resetPwdLoading = ref(false)
const resetPwdFormRef = ref<FormInstance>()
const resetPwdForm = reactive({ userId: '', username: '', newPassword: '', confirmPassword: '' })
const resetPwdRules = computed(() => ({
  newPassword: [{ required: true, validator: validatePasswordComplexity, trigger: 'blur' }],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    { validator: (_rule: any, value: string, callback: any) => {
      if (value !== resetPwdForm.newPassword) {
        callback(new Error('两次密码不一致'))
      } else {
        callback()
      }
    }, trigger: 'blur' }
  ],
}))

function roleLabel(r: string) { return { customer:'客户', engineer:'工程师', admin:'管理员' }[r] || r }

function parseSkillTags(tags: string): string[] {
  if (!tags) return []
  try { return JSON.parse(tags) } catch { return tags.split(',').map((s: string) => s.trim()) }
}

function formatMinutes(minutes: number): string {
  if (!minutes || minutes <= 0) return '—'
  if (minutes < 60) return `${minutes}分钟`
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  return m > 0 ? `${h}h${m}m` : `${h}小时`
}

onMounted(loadData)

async function loadData() {
  loading.value = true
  try {
    const res = await adminUserApi.list({ page: page.value, size: size.value, role: filters.role || undefined, status: filters.status ?? undefined, keyword: filters.keyword || undefined })
    users.value = res.data?.rows || []
    total.value = res.data?.total || 0
  } finally { loading.value = false }
}

function openCreate() {
  isEdit.value = false
  Object.assign(form, { id: '', username: '', real_name: '', password: '', role: 'customer', phone: '', email: '', skill_tags: '', level: '', rating: 5.0 })
  dialogVisible.value = true
}

function openEdit(row: any) {
  isEdit.value = true
  Object.assign(form, { id: row.id, username: row.username, real_name: row.real_name, password: '', role: row.role, phone: row.phone || '', email: row.email || '', skill_tags: row.engineer_profile?.skill_tags || '', level: row.engineer_profile?.level || '', rating: row.engineer_profile?.rating ?? 5.0 })
  dialogVisible.value = true
}

function openResetPwd(row: any) {
  Object.assign(resetPwdForm, { userId: row.id, username: row.username, newPassword: '', confirmPassword: '' })
  resetPwdVisible.value = true
}

async function submitForm() {
  if (!formRef.value) return
  await formRef.value.validate().catch(() => { return })
  submitting.value = true
  try {
    if (isEdit.value) {
      await adminUserApi.update(form.id, { real_name: form.real_name, phone: form.phone || undefined, email: form.email || undefined, skill_tags: form.skill_tags || undefined, level: form.level || undefined, rating: form.rating })
      ElMessage.success('已更新')
    } else {
      await adminUserApi.create({ username: form.username, real_name: form.real_name, password: form.password, role: form.role, phone: form.phone || undefined, email: form.email || undefined, skill_tags: form.skill_tags || undefined, level: form.level || undefined })
      ElMessage.success('已创建')
    }
    dialogVisible.value = false
    loadData()
  } finally { submitting.value = false }
}

async function submitResetPwd() {
  if (!resetPwdFormRef.value) return
  await resetPwdFormRef.value.validate().catch(() => { return })
  resetPwdLoading.value = true
  try {
    await adminUserApi.resetPassword(resetPwdForm.userId, resetPwdForm.newPassword)
    ElMessage.success('密码已重置')
    resetPwdVisible.value = false
  } finally { resetPwdLoading.value = false }
}

async function toggleStatus(row: any) {
  const newStatus = row.status === 1 ? 0 : 1
  const action = newStatus === 1 ? '启用' : '禁用'
  try {
    await ElMessageBox.confirm(`确定要${action}用户 "${row.username}" 吗？`, '操作确认', { type: 'warning' })
    await adminUserApi.toggleStatus(row.id, newStatus)
    row.status = newStatus
    ElMessage.success(`已${action}`)
  } catch { /* 用户取消 */ }
}
</script>

<style scoped>
.page-container { max-width: 1300px; margin: 0 auto; padding: 24px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.page-header h2 { font-size: 20px; font-weight: 700; color: #2d3436; margin: 0; }
.filter-bar { display: flex; gap: 10px; margin-bottom: 16px; align-items: center; flex-wrap: wrap; }
</style>
