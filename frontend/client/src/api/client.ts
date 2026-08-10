import axios from 'axios'
import type { AxiosInstance, AxiosRequestConfig, AxiosResponse } from 'axios'
import { ElMessage } from 'element-plus'

const TOKEN_KEY = 'ZHISHU_CLIENT_TOKEN'

const httpClient: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  timeout: 180000,
  // 不预设 Content-Type，axios 按 data 类型自动设置（JSON / multipart）
})

// 请求拦截器：注入 Token
httpClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem(TOKEN_KEY)
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// 响应拦截器：统一错误处理
httpClient.interceptors.response.use(
  (response: AxiosResponse) => {
    const { data } = response
    if (data.flag === false) {
      ElMessage.error(data.message || '操作失败')
      return Promise.reject(new Error(data.message))
    }
    return data
  },
  (error) => {
    if (error.response?.status === 401) {
      // 有 Authorization header → 会话过期；无 → 登录失败
      if (error.config?.headers?.Authorization) {
        localStorage.removeItem(TOKEN_KEY)
        window.location.href = '/login'
      } else {
        ElMessage.error(error.response?.data?.message || '登录失败')
      }
      return Promise.reject(error)
    }
    const message = error.response?.data?.message || error.message || '网络错误'
    ElMessage.error(message)
    return Promise.reject(error)
  }
)

export default httpClient
