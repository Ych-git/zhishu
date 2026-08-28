import httpClient from './client'

export const operationsApi = {
  celeryTasks: (params: { status?: string; page?: number; size?: number } = {}) =>
    httpClient.get('/admin/celery-tasks', { params }),
  retryCeleryTask: (id: string) => httpClient.post(`/admin/celery-tasks/${id}/retry`),
  outboxEvents: (params: { status?: string; page?: number; size?: number } = {}) =>
    httpClient.get('/admin/outbox-events', { params }),
  retryOutboxEvent: (id: string) => httpClient.post(`/admin/outbox-events/${id}/retry`),
  aiTasks: (params: { status?: number; page?: number; size?: number } = {}) =>
    httpClient.get('/ai/tasks', { params }),
}
