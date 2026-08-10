import httpClient from './client'

export const engineerAiApi = {
  /** 故障诊断 — POST /ai/diagnosis */
  diagnosis: (data: { ticket_id: string; title: string; description: string; attachments?: string[] }) =>
    httpClient.post('/ai/diagnosis', data),

  /** 知识库 RAG 问答 — POST /ai/rag/query */
  ragQuery: (data: { query: string; ticket_id?: string }) =>
    httpClient.post('/ai/rag/query', data),

  /** 工单总结 — POST /ai/summary/{ticket_id} */
  summary: (ticketId: string, data: { description: string; logs: { content: string; created_at: string }[]; comments: string[] }) =>
    httpClient.post(`/ai/summary/${ticketId}`, data),
}
