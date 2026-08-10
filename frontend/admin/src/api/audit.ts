import httpClient from './client'

export interface AuditLogParams {
  target_type?: string
  action?: string
  operator_id?: string
  target_id?: string
  start_date?: string
  end_date?: string
  page?: number
  size?: number
}

export const auditApi = {
  list: (params?: AuditLogParams) =>
    httpClient.get('/admin/audit-logs', { params }),
}
