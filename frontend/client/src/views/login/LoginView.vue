<template>
  <div class="login-page">
    <!-- 装饰浮动圆 -->
    <div class="bg-shapes">
      <div class="shape shape-1" />
      <div class="shape shape-2" />
      <div class="shape shape-3" />
    </div>

    <!-- 毛玻璃卡片 -->
    <div class="login-card">
      <div class="card-header">
        <div class="logo-icon"><el-icon :size="48"><Monitor /></el-icon></div>
        <h1>智枢</h1>
        <p>企业级售后服务与故障协同平台</p>
      </div>

      <!-- 双模式切换 -->
      <el-tabs v-model="activeTab" class="login-tabs" :before-leave="onTabSwitch">
        <el-tab-pane label="密码登录" name="password" />
        <el-tab-pane label="短信登录" name="sms" />
      </el-tabs>

      <!-- 密码登录 -->
      <el-form
        v-if="activeTab === 'password'"
        ref="pwdFormRef"
        :model="pwdForm"
        :rules="pwdRules"
        label-width="0"
        class="login-form"
      >
        <el-form-item prop="username">
          <el-input
            v-model="pwdForm.username"
            placeholder="用户名/手机号"
            size="large"
            :prefix-icon="User"
            @keyup.enter="handlePwdLogin"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="pwdForm.password"
            type="password"
            placeholder="密码"
            size="large"
            show-password
            :prefix-icon="Lock"
            @keyup.enter="handlePwdLogin"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" :loading="loading" class="login-btn" @click="handlePwdLogin">
            {{ loading ? '登录中...' : '登 录' }}
          </el-button>
        </el-form-item>
      </el-form>

      <!-- 短信登录 -->
      <el-form
        v-if="activeTab === 'sms'"
        ref="smsFormRef"
        :model="smsForm"
        :rules="smsRules"
        label-width="0"
        class="login-form"
      >
        <el-form-item prop="phone_number">
          <el-input
            v-model="smsForm.phone_number"
            placeholder="手机号"
            size="large"
            :prefix-icon="Phone"
            maxlength="11"
            @keyup.enter="handleSmsLogin"
          />
        </el-form-item>
        <el-form-item prop="verify_code">
          <SmsCodeInput
            v-model="smsForm.verify_code"
            :phone="smsForm.phone_number"
            scene="login"
            placeholder="短信验证码"
            @enter="handleSmsLogin"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" :loading="loading" class="login-btn" @click="handleSmsLogin">
            {{ loading ? '登录中...' : '登 录' }}
          </el-button>
        </el-form-item>
      </el-form>

      <div class="extra-links">
        <router-link to="/register" class="link">注册账号</router-link>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { User, Lock, Phone, Monitor } from '@element-plus/icons-vue'
import { authApi } from '@/api/auth'
import { ElMessage } from 'element-plus'
import type { FormInstance } from 'element-plus'
import SmsCodeInput from '@/components/common/SmsCodeInput.vue'

const router = useRouter()
const userStore = useUserStore()
const loading = ref(false)
const activeTab = ref('password')

// ── 密码登录表单 ──
const pwdFormRef = ref<FormInstance>()
const pwdForm = reactive({ username: '', password: '' })
const pwdRules = {
  username: [{ required: true, message: '请输入用户名或手机号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

// ── 短信登录表单 ──
const smsFormRef = ref<FormInstance>()
const smsForm = reactive({ phone_number: '', verify_code: '' })
const smsRules = {
  phone_number: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的11位手机号', trigger: 'blur' },
  ],
  verify_code: [
    { required: true, message: '请输入验证码', trigger: 'blur' },
    { pattern: /^\d{6}$/, message: '验证码为6位数字', trigger: 'blur' },
  ],
}

// ── 切换 tab 时清空表单校验 ──
function onTabSwitch() {
  pwdFormRef.value?.resetFields()
  smsFormRef.value?.resetFields()
}

// ── 登录成功后的统一处理 ──
function onLoginSuccess(res: any) {
  const { access_token, refresh_token, user } = res.data
  userStore.setAuth(access_token, refresh_token)
  userStore.setUserInfo({ id: user.id, username: user.username, realName: user.real_name, role: user.role, phone: user.phone, email: user.email })
  ElMessage.success('登录成功')
  router.push('/')
}

// ── 密码登录 ──
async function handlePwdLogin() {
  if (!pwdFormRef.value) return
  try {
    await pwdFormRef.value.validate()
  } catch {
    return
  }
  loading.value = true
  try {
    const res = await authApi.login(pwdForm)
    onLoginSuccess(res)
  } finally {
    loading.value = false
  }
}

// ── 短信登录 ──
async function handleSmsLogin() {
  if (!smsFormRef.value) return
  try {
    await smsFormRef.value.validate()
  } catch {
    return
  }
  loading.value = true
  try {
    const res = await authApi.smsLogin({
      phone_number: smsForm.phone_number,
      verify_code: smsForm.verify_code,
    })
    onLoginSuccess(res)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 40%, #6C5CE7 100%);
  position: relative;
  overflow: hidden;
}

/* 装饰浮动 */
.bg-shapes { position: absolute; inset: 0; pointer-events: none; }
.shape {
  position: absolute; border-radius: 50%; opacity: .12;
  animation: float 6s ease-in-out infinite;
}
.shape-1 { width: 400px; height: 400px; background: #fff; top: -100px; left: -100px; animation-delay: 0s; }
.shape-2 { width: 300px; height: 300px; background: #fff; bottom: -80px; right: -60px; animation-delay: 2s; }
.shape-3 { width: 200px; height: 200px; background: #fff; top: 50%; left: 60%; animation-delay: 4s; }

@keyframes float {
  0%, 100% { transform: translateY(0) scale(1); }
  50% { transform: translateY(-20px) scale(1.05); }
}

/* 毛玻璃卡片 */
.login-card {
  width: 420px;
  padding: 40px 40px 36px;
  background: rgba(255,255,255,.92);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-radius: 20px;
  box-shadow: 0 20px 60px rgba(0,0,0,.15);
  position: relative;
  z-index: 1;
}

.card-header { text-align: center; margin-bottom: 20px; }
.logo-icon { display: flex; justify-content: center; color: var(--color-primary); margin-bottom: 8px; }
.card-header h1 { font-size: 28px; font-weight: 800; color: #2d3436; margin: 0 0 8px; letter-spacing: 4px; }
.card-header p { font-size: 13px; color: #b2bec3; margin: 0; }

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: .7; transform: scale(1.08); }
}

.login-tabs { margin-bottom: 8px; }

.login-form { margin-top: 4px; }
.login-btn { width: 100%; height: 44px; font-size: 16px; letter-spacing: 4px; }
.extra-links { text-align: center; width: 100%; margin-top: 4px; }
.extra-links .link { color: #6c5ce7; font-size: 13px; text-decoration: none; }
.extra-links .link:hover { text-decoration: underline; }
</style>
