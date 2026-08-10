<template>
  <div class="profile-page">
    <div class="page-header">
      <div>
        <h2>个人中心</h2>
        <p class="subtitle">管理您的账户信息</p>
      </div>
    </div>

    <!-- 用户信息卡片 -->
    <div class="content-card animate-in" style="margin-bottom:16px">
      <div class="card-body">
        <div class="profile-info">
          <el-avatar :size="64" style="background:var(--gradient-primary);font-size:24px;font-weight:700">
            {{ (userStore.userInfo?.username || '?')[0].toUpperCase() }}
          </el-avatar>
          <div class="info-text">
            <h3>{{ userStore.userInfo?.username }}</h3>
            <p>{{ roleLabel }}{{ userStore.userInfo?.phone ? ' · ' + maskPhone(userStore.userInfo.phone) : '' }}</p>
          </div>
        </div>
      </div>
    </div>

    <!-- 账号信息 -->
    <div class="content-card animate-in animate-in-delay-1">
      <div class="card-header">
        <span class="card-title">账号信息</span>
      </div>
      <div class="card-body">
        <div class="account-section">
          <div class="info-rows">
            <div class="info-row"><span class="label">用户名</span><span>{{ userStore.userInfo?.username }}</span></div>
            <div class="info-row"><span class="label">手机号</span><span>{{ userStore.userInfo?.phone || '未绑定' }}</span></div>
            <div class="info-row"><span class="label">邮箱</span><span>{{ userStore.userInfo?.email || '未绑定' }}</span></div>
            <div class="info-row"><span class="label">角色</span><span>{{ roleLabel }}</span></div>
          </div>
          <div class="account-actions">
            <el-button type="primary" @click="openProfileDialog">编辑个人信息</el-button>
            <el-button @click="showPasswordDialog = true">修改密码</el-button>
            <el-button type="danger" plain @click="handleLogout">退出登录</el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 修改密码弹窗 -->
    <el-dialog v-model="showPasswordDialog" title="修改密码" width="380px">
      <el-form ref="pwdFormRef" :model="pwdForm" :rules="pwdRules" label-width="0">
        <el-form-item prop="old_password">
          <el-input v-model="pwdForm.old_password" type="password" placeholder="旧密码" show-password />
        </el-form-item>
        <el-form-item prop="new_password">
          <el-input v-model="pwdForm.new_password" type="password" placeholder="新密码（至少8位）" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showPasswordDialog = false">取消</el-button>
        <el-button type="primary" :loading="pwdLoading" @click="changePassword">确认</el-button>
      </template>
    </el-dialog>

    <!-- 编辑个人信息弹窗 -->
    <el-dialog v-model="showProfileDialog" title="编辑个人信息" width="380px">
      <el-form :model="profileForm" label-width="60px">
        <el-form-item label="姓名">
          <el-input v-model="profileForm.real_name" placeholder="真实姓名（选填）" />
        </el-form-item>
        <el-form-item label="手机">
          <el-input v-model="profileForm.phone" placeholder="手机号" maxlength="11" />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="profileForm.email" placeholder="邮箱" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showProfileDialog = false">取消</el-button>
        <el-button type="primary" :loading="profileLoading" @click="updateProfile">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { authApi } from '@/api/auth'
import { ElMessage } from 'element-plus'
import type { FormInstance } from 'element-plus'

const router = useRouter()
const userStore = useUserStore()

const roleLabel = computed(() => {
  const map: Record<string, string> = { customer: '客户', engineer: '工程师', admin: '管理员' }
  return map[userStore.userInfo?.role || ''] || userStore.userInfo?.role || ''
})

function maskPhone(phone: string) {
  if (!phone || phone.length < 7) return phone
  return phone.slice(0, 3) + '****' + phone.slice(-4)
}

// 密码修改
const showPasswordDialog = ref(false)
const pwdLoading = ref(false)
const pwdFormRef = ref<FormInstance>()
const pwdForm = reactive({ old_password: '', new_password: '' })
const pwdRules = {
  old_password: [{ required: true, message: '请输入旧密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '密码至少8位', trigger: 'blur' },
  ],
}

// 个人信息编辑
const showProfileDialog = ref(false)
const profileLoading = ref(false)
const profileForm = reactive({ real_name: '', phone: '', email: '' })

function openProfileDialog() {
  profileForm.real_name = userStore.userInfo?.realName || ''
  profileForm.phone = userStore.userInfo?.phone || ''
  profileForm.email = userStore.userInfo?.email || ''
  showProfileDialog.value = true
}

async function changePassword() {
  if (!pwdFormRef.value) return
  await pwdFormRef.value.validate().catch(() => { return })
  pwdLoading.value = true
  try {
    await authApi.changePassword(pwdForm.old_password, pwdForm.new_password)
    ElMessage.success('密码已修改')
    showPasswordDialog.value = false
    pwdForm.old_password = ''
    pwdForm.new_password = ''
  } finally { pwdLoading.value = false }
}

async function updateProfile() {
  profileLoading.value = true
  try {
    const res: any = await authApi.updateProfile({
      real_name: profileForm.real_name || undefined,
      phone: profileForm.phone || undefined,
      email: profileForm.email || undefined,
    })
    ElMessage.success('个人信息已更新')
    showProfileDialog.value = false
    // 用服务端返回的最新数据同步 store
    if (res?.data && userStore.userInfo) {
      userStore.userInfo.realName = res.data.real_name
      userStore.userInfo.phone = res.data.phone
      userStore.userInfo.email = res.data.email
      localStorage.setItem('ZHISHU_CLIENT_USER', JSON.stringify(userStore.userInfo))
    }
  } finally { profileLoading.value = false }
}

async function handleLogout() {
  try { await authApi.logout() } catch { /* ignore */ }
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.profile-page { max-width: 900px; margin: 0 auto; }

.profile-info {
  display: flex;
  align-items: center;
  gap: 16px;
}

.info-text h3 {
  margin: 0 0 4px;
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

.info-text p {
  margin: 0;
  color: var(--text-secondary);
  font-size: 13px;
}

.account-section { padding: 8px 0; }
.info-rows { margin-bottom: 20px; }
.info-row {
  display: flex; padding: 10px 0; border-bottom: 1px solid var(--border-light, #f0f0f0);
}
.info-row .label { width: 80px; color: var(--text-secondary); font-size: 13px; }
.info-row span:last-child { color: var(--text-primary); font-size: 14px; font-weight: 500; }
.account-actions { display: flex; gap: 10px; }
</style>
