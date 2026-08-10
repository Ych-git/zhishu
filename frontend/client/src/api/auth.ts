import httpClient from './client'

export interface LoginParams {
  username: string
  password: string
}

export interface SmsLoginParams {
  phone_number: string
  verify_code: string
}

export interface SendSmsParams {
  phone_number: string
  scene: 'login' | 'register'
}

export interface TokenData {
  access_token: string
  refresh_token: string
  user: {
    id: string
    username: string
    real_name: string
    role: string
    phone?: string | null
    email?: string | null
  }
}

export interface RegisterParams {
  username: string
  phone: string
  verify_code: string
  password: string
  confirm_password: string
}

export const authApi = {
  /** 密码登录 — 用户名或手机号 */
  login: (data: LoginParams) =>
    httpClient.post('/auth/login', data),

  /** 短信验证码登录 */
  smsLogin: (data: SmsLoginParams) =>
    httpClient.post('/auth/login/sms', data),

  /** 发送短信验证码 */
  sendSms: (data: SendSmsParams) =>
    httpClient.post('/auth/send-sms', data),

  logout: () =>
    httpClient.post('/auth/logout'),

  refresh: (refreshToken: string) =>
    httpClient.post('/auth/refresh', { refresh_token: refreshToken }),

  getMe: () =>
    httpClient.get('/auth/me'),

  /** 短信验证码注册 */
  register: (data: RegisterParams) =>
    httpClient.post('/auth/register', data),

  changePassword: (oldPassword: string, newPassword: string) =>
    httpClient.put('/auth/me/password', { old_password: oldPassword, new_password: newPassword }),

  updateProfile: (data: { real_name?: string; phone?: string; email?: string }) =>
    httpClient.put('/auth/me/profile', data),
}
