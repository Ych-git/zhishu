import httpClient from './client'

export const fileApi = {
  upload: (formData: FormData) =>
    httpClient.post('/files/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
}
