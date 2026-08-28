import httpClient from './client'

export const orderApi = {
  create: (quotation_id: string) =>
    httpClient.post('/client/orders', { quotation_id }),

  myList: (params: { page?: number; size?: number; status?: string; search?: string }) =>
    httpClient.get('/client/orders', { params }),

  detail: (id: string) =>
    httpClient.get(`/client/orders/${id}`),

  cancel: (id: string) =>
    httpClient.post(`/client/orders/${id}/cancel`),
}

export const paymentApi = {
  create: (orderId: string, channel: string) =>
    httpClient.post(`/payment/create/${orderId}`, { channel }),

  status: (orderId: string) =>
    httpClient.get(`/payment/status/${orderId}`),
}
