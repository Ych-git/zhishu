import httpClient from './client'

export const quotationApi = {
  getByTicket: (ticketId: string) =>
    httpClient.get(`/client/quotations/${ticketId}`),

  confirm: (quotationId: string) =>
    httpClient.post(`/client/quotations/${quotationId}/confirm`),

  select: (quotationId: string) =>
    httpClient.post(`/client/quotations/${quotationId}/select`),

  reject: (quotationId: string) =>
    httpClient.post(`/client/quotations/${quotationId}/reject`),
}
