import httpClient from './client'

export const engineerProfileApi = {
  getMyProfile: () =>
    httpClient.get('/engineer/profile'),

  updateMyProfile: (data: { skill_tags?: string; level?: string }) =>
    httpClient.put('/engineer/profile', data),
}
