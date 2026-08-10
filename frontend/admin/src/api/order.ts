import httpClient from './client'

export const adminOrderApi = {
  list: (params?: { page?: number; size?: number; status?: string; search?: string }) =>
    httpClient.get('/admin/orders', { params }),

  detail: (id: string) =>
    httpClient.get(`/admin/orders/${id}`),

  subOrders: (id: string) =>
    httpClient.get(`/admin/orders/${id}/sub`),

  cancel: (id: string) =>
    httpClient.put(`/admin/orders/${id}/cancel`),
}
