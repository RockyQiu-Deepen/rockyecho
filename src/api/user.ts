import request from '../utils/request'

//获取用户详细
export const userDetailsApi = (id: number | string | string[]) => {
  return request({
    url: `/user/detail?uid=${id}`,
    method: 'GET',
  })
}

//获取用户歌单
export const userPlaylistApi = (id: number | string | string[]) => {
  return request({
    url: `/user/playlist?uid=${id}`,
    method: 'GET',
  })
}

// 获取用户关注列表
export const userFollowsApi = (id: number | string | string[]) => {
  return request({
    url: `/user/follows?uid=${id}&limit=99`,
    method: 'GET',
  })
}

// 获取用户粉丝列表
export const userFollowedsApi = (id: number | string | string[]) => {
  return request({
    url: `/user/followeds?uid=${id}&limit=99`,
    method: 'GET',
  })
}

// ==== 系统 API ====
// 获取系统用户歌单
export const sysUserPlaylistApi = (uid?: number | string | string[]) => {
  let u = `sys-api/music/playlists/`
  if (uid) u += `?uid=${uid}`
  return request({
    baseURL: '/',
    url: u,
    method: 'GET',
  })
}

// 修改系统详细资料
export const sysProfileUpdateApi = (data: any) => {
  return request({
    baseURL: '/',
    url: `sys-api/users/me/update/`,
    method: 'PATCH',
    data,
  })
}

// 创建系统用户歌单
export const sysCreatePlaylistApi = (data: {name: string, description?: string}) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/playlists/`,
    method: 'POST',
    data,
  })
}
