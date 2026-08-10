<template>
  <div class="login-page">
    <div class="bg-shapes">
      <div class="shape shape-1" />
      <div class="shape shape-2" />
      <div class="shape shape-3" />
    </div>

    <div class="login-card">
      <div class="card-header">
        <div class="logo-icon"><el-icon :size="48"><Monitor /></el-icon></div>
        <h1>注册账号</h1>
        <p>加入智枢 · 体验智能售后服务</p>
      </div>

      <el-form ref="formRef" :model="form" :rules="rules" label-width="0" class="login-form">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" size="large" />
        </el-form-item>
        <el-form-item prop="phone">
          <el-input v-model="form.phone" placeholder="手机号" size="large" maxlength="11" />
        </el-form-item>
        <el-form-item prop="verify_code">
          <SmsCodeInput
            v-model="form.verify_code"
            :phone="form.phone"
            scene="register"
            placeholder="短信验证码"
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="密码（至少8位，含大小写字母和数字）"
            size="large"
            show-password
          />
        </el-form-item>
        <el-form-item prop="confirm_password">
          <el-input
            v-model="form.confirm_password"
            type="password"
            placeholder="确认密码"
            size="large"
            show-password
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" :loading="loading" class="login-btn" @click="handleRegister">
            {{ loading ? '注册中...' : '注 册' }}
          </el-button>
        </el-form-item>
        <el-form-item>
          <div class="extra-links">
            已有账号？<router-link to="/login" class="link">返回登录</router-link>
          </div>
        </el-form-item>
      </el-form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { authApi } from '@/api/auth'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { Monitor } from '@element-plus/icons-vue'
import SmsCodeInput from '@/components/common/SmsCodeInput.vue'

const router = useRouter()
const formRef = ref<FormInstance>()
const loading = ref(false)

const form = reactive({
  username: '',
  phone: '',
  verify_code: '',
  password: '',
  confirm_password: '',
})

// 自定义确认密码校验
const validateConfirmPassword = (_rule: any, value: string, callback: Function) => {
  if (!value) {
    callback(new Error('请再次输入密码'))
  } else if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const rules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 2, max: 20, message: '用户名长度为2-20个字符', trigger: 'blur' },
  ],
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的11位手机号', trigger: 'blur' },
  ],
  verify_code: [
    { required: true, message: '请输入短信验证码', trigger: 'blur' },
    { pattern: /^\d{6}$/, message: '验证码为6位数字', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, message: '密码至少8位', trigger: 'blur' },
    { pattern: /[A-Z]/, message: '密码必须包含大写字母', trigger: 'blur' },
    { pattern: /[a-z]/, message: '密码必须包含小写字母', trigger: 'blur' },
    { pattern: /\d/, message: '密码必须包含数字', trigger: 'blur' },
  ],
  confirm_password: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' },
  ],
}

async function handleRegister() {
  if (!formRef.value) return
  await formRef.value.validate().catch(() => { return })
  loading.value = true
  try {
    await authApi.register({
      username: form.username,
      phone: form.phone,
      verify_code: form.verify_code,
      password: form.password,
      confirm_password: form.confirm_password,
    })
    ElMessage.success('注册成功，请登录')
    router.push('/login')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  display: flex; justify-content: center; align-items: center; min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 50%, #f093fb 100%);
  position: relative; overflow: hidden;
}
.bg-shapes { position: absolute; inset: 0; pointer-events: none; }
.shape { position: absolute; border-radius: 50%; opacity: .12; animation: float 6s ease-in-out infinite; }
.shape-1 { width: 400px; height: 400px; background: #fff; top: -100px; left: -100px; animation-delay: 0s; }
.shape-2 { width: 300px; height: 300px; background: #fff; bottom: -80px; right: -60px; animation-delay: 2s; }
.shape-3 { width: 200px; height: 200px; background: #fff; top: 50%; left: 60%; animation-delay: 4s; }
@keyframes float { 0%,100% { transform: translateY(0) scale(1); } 50% { transform: translateY(-20px) scale(1.05); } }
.login-card {
  width: 420px; padding: 36px 40px 32px;
  background: rgba(255,255,255,.92); backdrop-filter: blur(20px);
  border-radius: 20px; box-shadow: 0 20px 60px rgba(0,0,0,.15); position: relative; z-index: 1;
}
.card-header { text-align: center; margin-bottom: 20px; }
.logo-icon { display: flex; justify-content: center; color: var(--color-primary); margin-bottom: 8px; }
.card-header h1 { font-size: 24px; font-weight: 800; color: #2d3436; margin: 0 0 6px; letter-spacing: 4px; }
.card-header p { font-size: 13px; color: #b2bec3; margin: 0; }
.login-form { margin-top: 4px; }
.login-btn { width: 100%; height: 44px; font-size: 16px; letter-spacing: 4px; }
.extra-links { text-align: center; width: 100%; font-size: 13px; color: #b2bec3; }
.extra-links .link { color: #6c5ce7; text-decoration: none; }
.extra-links .link:hover { text-decoration: underline; }
</style>
