import httpClient from './client'

export interface UserListParams {
  role?: string
  status?: number
  keyword?: string
  page?: number
  size?: number
}

export interface UserCreateData {
  username: string
  real_name: string
  password: string
  role: string
  phone?: string
  email?: string
  skill_tags?: string
  level?: string
}

export interface UserUpdateData {
  real_name?: string
  phone?: string
  email?: string
  skill_tags?: string
  level?: string
  rating?: number
}

export const adminUserApi = {
  list: (params?: UserListParams) =>
    httpClient.get('/admin/users', { params }),

  detail: (id: string) =>
    httpClient.get(`/admin/users/${id}`),

  create: (data: UserCreateData) =>
    httpClient.post('/admin/users', data),

  update: (id: string, data: UserUpdateData) =>
    httpClient.put(`/admin/users/${id}`, data),

  toggleStatus: (id: string, status: number) =>
    httpClient.put(`/admin/users/${id}/status`, null, { params: { status } }),

  resetPassword: (id: string, newPassword: string) =>
    httpClient.put(`/admin/users/${id}/reset-password`, { new_password: newPassword }),

  delete: (id: string) =>
    httpClient.delete(`/admin/users/${id}`),
}
