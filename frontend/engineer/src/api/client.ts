import axios from 'axios'
import type { AxiosInstance, AxiosResponse } from 'axios'
import { ElMessage } from 'element-plus'

const TOKEN_KEY = 'ZHISHU_ENGINEER_TOKEN'

const httpClient: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  timeout: 180000,
  // 不预设 Content-Type，axios 按 data 类型自动设置（JSON / multipart）
})

httpClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
}, (error) => Promise.reject(error))

httpClient.interceptors.response.use(
  (response: AxiosResponse) => {
    const { data } = response
    if (data.flag === false) { ElMessage.error(data.message || '操作失败'); return Promise.reject(new Error(data.message)) }
    return data
  },
  (error) => {
    if (error.response?.status === 401) {
      if (error.config?.headers?.Authorization) {
        localStorage.removeItem(TOKEN_KEY)
        window.location.href = '/login'
      } else {
        ElMessage.error(error.response?.data?.message || '登录失败')
      }
      return Promise.reject(error)
    }
    ElMessage.error(error.response?.data?.message || error.message || '网络错误')
    return Promise.reject(error)
  }
)

export default httpClient
