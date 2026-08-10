import httpClient from './client'

export const knowledgeApi = {
  list: (params?: { category_id?: string; page?: number; size?: number }) =>
    httpClient.get('/knowledge', { params }),

  search: (q: string, category_id?: string) =>
    httpClient.get('/knowledge/search', { params: { q, category_id } }),

  detail: (id: string) =>
    httpClient.get(`/knowledge/${id}`),

  categories: () =>
    httpClient.get('/categories'),
}
