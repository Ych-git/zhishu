import httpClient from './client'

export const adminTicketApi = {
  list: (params?: { status?: string; priority?: string; page?: number; size?: number; search?: string }) =>
    httpClient.get('/admin/tickets', { params }),

  detail: (id: string) =>
    httpClient.get(`/admin/tickets/${id}`),

  manualDispatch: (id: string, data: { engineer_id: string }) =>
    httpClient.put(`/admin/tickets/${id}/manual-dispatch`, data),

  close: (id: string, reason: string) =>
    httpClient.put(`/admin/tickets/${id}/close`, { reason }),

  transition: (id: string, toStatus: string, reason?: string) =>
    httpClient.put(`/admin/tickets/${id}/transition`, { to_status: toStatus, reason }),
}
