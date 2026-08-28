import httpClient from './client'

export const adminKnowledgeApi = {
  create: (data: { title: string; content: string; category_id?: string; tags?: string[]; status?: number }) =>
    httpClient.post('/admin/knowledge', data),

  update: (id: string, data: { title?: string; content?: string; category_id?: string; tags?: string[] }) =>
    httpClient.put(`/admin/knowledge/${id}`, data),

  delete: (id: string) =>
    httpClient.delete(`/admin/knowledge/${id}`),

  // 草稿审核
  listDrafts: (params?: { page?: number; size?: number }) =>
    httpClient.get('/admin/knowledge/drafts', { params }),

  publishDraft: (id: string, data?: { title?: string; content?: string; category_id?: string; tags?: string[] }) =>
    httpClient.put(`/admin/knowledge/drafts/${id}/publish`, data || {}),

  rejectDraft: (id: string) =>
    httpClient.delete(`/admin/knowledge/drafts/${id}`),

  listCandidates: (params?: { page?: number; size?: number }) =>
    httpClient.get('/admin/knowledge-candidates', { params }),

  approveCandidate: (id: string, data: {
    proposal_type: 'create' | 'merge'
    target_article_id?: string
    title: string
    content: string
    category_id?: string
    tags: string[]
    review_note?: string
  }) => httpClient.post(`/admin/knowledge-candidates/${id}/approve`, data),

  rejectCandidate: (id: string, review_note: string) =>
    httpClient.post(`/admin/knowledge-candidates/${id}/reject`, { review_note }),
}
