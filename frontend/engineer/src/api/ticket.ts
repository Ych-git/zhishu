import httpClient from './client'

export interface AIAnalysisResult {
  ticket_id?: string; category?: string; priority?: string
  possible_causes?: string[]; suggestions?: string[]
  related_knowledge?: string[]; degraded?: boolean
}

export interface EngineerTicketBrief {
  id: string; title: string; category: string | null; priority: string; status: string
  creator_id: string; assignee_id: string | null; is_locked: number
  created_at: string; accept_time: string | null; close_time: string | null
}

export interface EngineerTicketDetail extends EngineerTicketBrief {
  description: string; quotation_id: string | null; order_id: string | null
  ai_analysis: AIAnalysisResult | null; ai_dispatch: Record<string, unknown> | null; resolve_time: string | null
}

export const engineerTicketApi = {
  list: (params?: { status?: string; priority?: string; page?: number; size?: number; search?: string }) =>
    httpClient.get('/engineer/tickets', { params }),

  detail: (id: string) =>
    httpClient.get(`/engineer/tickets/${id}`),

  accept: (id: string) =>
    httpClient.put(`/engineer/tickets/${id}/accept`),

  process: (id: string, data: { content: string }) =>
    httpClient.put(`/engineer/tickets/${id}/process`, data),

  submit: (id: string, data: { summary: string }) =>
    httpClient.put(`/engineer/tickets/${id}/submit`, data),

  addComment: (id: string, content: string) =>
    httpClient.post(`/engineer/tickets/${id}/comments`, { content }),
}
