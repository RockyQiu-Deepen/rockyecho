import request from '../utils/request'

export const sysAdminDashboardApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/dashboard/',
    method: 'GET',
  })
}

export const sysAdminSongsApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/songs/',
    method: 'GET',
  })
}

export const sysAdminCreateSongApi = (data: FormData) => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/songs/',
    method: 'POST',
    data,
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
}

export const sysAdminUpdateSongApi = (id: number | string, data: any) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/admin/songs/${id}/`,
    method: 'PATCH',
    data,
  })
}

export const sysAdminDeleteSongApi = (id: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/admin/songs/${id}/`,
    method: 'DELETE',
  })
}

export const sysAdminUsersApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/users/',
    method: 'GET',
  })
}

export const sysAdminRecommendationEvaluationApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/recommendation/evaluation/',
    method: 'GET',
  })
}

export const sysAdminMusicAnalysisApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/music-analysis/',
    method: 'GET',
  })
}

export const sysAdminBatchAnalyzeMusicApi = (data: { limit?: number; force?: boolean; deleteSource?: boolean } = {}) => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/music-analysis/',
    method: 'POST',
    data,
  })
}

export const sysAdminAnalyzeSongApi = (id: number | string, data: { force?: boolean; deleteSource?: boolean } = {}) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/admin/songs/${id}/analyze/`,
    method: 'POST',
    data,
  })
}

export const sysAdminUpdateUserApi = (id: number | string, data: any) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/admin/users/${id}/`,
    method: 'PATCH',
    data,
  })
}

export const sysAdminNeteaseStatusApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/netease/status/',
    method: 'GET',
  })
}

export const sysAdminNeteaseQrKeyApi = () => {
  return request({
    baseURL: '/',
    url: `sys-api/music/admin/netease/qr/key/?timestamp=${Date.now()}`,
    method: 'GET',
  })
}

export const sysAdminNeteaseQrCreateApi = (key: string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/admin/netease/qr/create/?key=${key}&timestamp=${Date.now()}`,
    method: 'GET',
  })
}

export const sysAdminNeteaseQrCheckApi = (key: string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/admin/netease/qr/check/?key=${key}&timestamp=${Date.now()}`,
    method: 'GET',
  })
}

export const sysAdminNeteaseLogoutApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/admin/netease/logout/',
    method: 'POST',
  })
}
