import httpClient from './client'

export interface QuotationBrief {
  id: string; quotation_no: string; quotation_type: string
  ticket_id: string; total_amount: number; status: string
  is_locked: number; creator_id: string
  expire_time: string | null; confirmed_at: string | null; created_at: string
}

export interface QuotationDetail extends QuotationBrief {
  parent_quotation_id: string | null
  service_fee: number; repair_fee: number; parts_fee: number; remark: string | null
}

export const engineerQuotationApi = {
  create: (data: {
    ticket_id: string; service_fee: number; repair_fee: number
    parts_fee: number; remark?: string; dispatch_id?: string
  }) => httpClient.post('/engineer/quotations', data),

  createAdditional: (data: {
    ticket_id: string; parent_quotation_id: string
    service_fee: number; repair_fee: number; parts_fee: number; remark?: string
  }) => httpClient.post('/engineer/quotations/additional', data),

  list: (params?: { page?: number; size?: number }) =>
    httpClient.get('/engineer/quotations', { params }),

  getDispatches: () => httpClient.get('/engineer/dispatches'),
}
