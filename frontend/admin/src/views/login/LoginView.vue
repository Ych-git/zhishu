<template>
  <div class="login-page">
    <div class="bg-shapes">
      <div class="shape shape-1" />
      <div class="shape shape-2" />
      <div class="shape shape-3" />
    </div>

    <div class="login-card">
      <div class="card-header">
        <div class="logo-icon"><el-icon :size="48"><DataAnalysis /></el-icon></div>
        <h1>智枢 · 管理端</h1>
        <p>全局数据看板 · 运营管理中心</p>
      </div>

      <el-form ref="formRef" :model="form" :rules="rules" label-width="0" class="login-form">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" size="large" :prefix-icon="User" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="form.password" type="password" placeholder="密码" size="large" show-password :prefix-icon="Lock" @keyup.enter="handleLogin" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" :loading="loading" class="login-btn" @click="handleLogin">
            {{ loading ? '登录中...' : '登 录' }}
          </el-button>
        </el-form-item>
      </el-form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { User, Lock, DataAnalysis } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { authApi } from '@/api/auth'

const router = useRouter()
const userStore = useUserStore()
const loading = ref(false)

const form = reactive({ username: '', password: '' })
const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  loading.value = true
  try {
    const res = await authApi.login(form)
    const { access_token, refresh_token, user } = res.data
    if (user.role !== 'admin') { ElMessage.error('仅管理员可登录此端'); return }
    userStore.setAuth(access_token, refresh_token)
    userStore.setUserInfo({ id: user.id, username: user.username, realName: user.real_name, role: user.role, phone: user.phone, email: user.email })
    ElMessage.success('登录成功')
    router.push('/dashboard')
  } catch { /* handled by interceptor */ }
  finally { loading.value = false }
}
</script>

<style scoped>
.login-page {
  display: flex; justify-content: center; align-items: center; min-height: 100vh;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 40%, #6C5CE7 100%);
  position: relative; overflow: hidden;
}
.bg-shapes { position: absolute; inset: 0; pointer-events: none; }
.shape { position: absolute; border-radius: 50%; opacity: .10; animation: float 6s ease-in-out infinite; }
.shape-1 { width: 400px; height: 400px; background: #fff; top: -100px; left: -100px; animation-delay: 0s; }
.shape-2 { width: 300px; height: 300px; background: #fff; bottom: -80px; right: -60px; animation-delay: 2s; }
.shape-3 { width: 200px; height: 200px; background: #fff; top: 50%; left: 60%; animation-delay: 4s; }
@keyframes float { 0%,100% { transform: translateY(0) scale(1); } 50% { transform: translateY(-20px) scale(1.05); } }
.login-card {
  width: 420px; padding: 48px 40px 36px;
  background: rgba(255,255,255,.92); backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px);
  border-radius: 20px; box-shadow: 0 20px 60px rgba(0,0,0,.15); position: relative; z-index: 1;
}
.card-header { text-align: center; margin-bottom: 32px; }
.logo-icon { display: flex; justify-content: center; color: var(--color-primary); margin-bottom: 8px; }
.card-header h1 { font-size: 28px; font-weight: 800; color: #2d3436; margin: 0 0 8px; letter-spacing: 4px; }
.card-header p { font-size: 13px; color: #b2bec3; margin: 0; }
@keyframes pulse { 0%,100% { opacity: 1; transform: scale(1); } 50% { opacity: .7; transform: scale(1.08); } }
.login-form { margin-top: 8px; }
.login-btn { width: 100%; height: 44px; font-size: 16px; letter-spacing: 4px; }
</style>
