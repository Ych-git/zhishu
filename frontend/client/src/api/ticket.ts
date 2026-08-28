import httpClient from './client'

export interface AIAnalysisResult {
  ticket_id?: string
  category?: string
  priority?: string
  possible_causes?: string[]
  suggestions?: string[]
  related_knowledge?: string[]
  degraded?: boolean
}

export interface TicketBrief {
  id: string; title: string; category: string | null; priority: string; status: string
  creator_id: string; assignee_id: string | null; is_locked: number
  created_at: string; accept_time: string | null; close_time: string | null
}

export interface TicketDetail extends TicketBrief {
  description: string; quotation_id: string | null; order_id: string | null
  ai_analysis: AIAnalysisResult | null; ai_dispatch: Record<string, unknown> | null; resolve_time: string | null
}

export const ticketApi = {
  create: (data: { title: string; description: string; category?: string; priority?: string }) =>
    httpClient.post('/tickets', data),

  myList: (params: { page?: number; size?: number; status?: string; search?: string }) =>
    httpClient.get('/tickets/my', { params }),

  detail: (id: string) =>
    httpClient.get(`/tickets/${id}`),

  confirm: (id: string, data: { score: number; comment?: string }) =>
    httpClient.post(`/tickets/${id}/confirm`, data),

  cancel: (id: string) =>
    httpClient.post(`/tickets/${id}/cancel`),
}
