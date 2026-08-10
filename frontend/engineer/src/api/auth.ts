import httpClient from './client'

export interface LoginParams {
  username: string
  password: string
}

export interface TokenData {
  access_token: string
  refresh_token: string
  user: {
    id: string
    username: string
    real_name: string
    role: string
  }
}

export const authApi = {
  login: (data: LoginParams) =>
    httpClient.post('/auth/login', data),

  logout: () =>
    httpClient.post('/auth/logout'),

  refresh: (refreshToken: string) =>
    httpClient.post('/auth/refresh', { refresh_token: refreshToken }),

  getMe: () =>
    httpClient.get('/auth/me'),

  changePassword: (oldPassword: string, newPassword: string) =>
    httpClient.put('/auth/me/password', { old_password: oldPassword, new_password: newPassword }),

  updateProfile: (data: { real_name?: string; phone?: string; email?: string }) =>
    httpClient.put('/auth/me/profile', data),
}
