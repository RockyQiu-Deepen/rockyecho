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
export const sysCreatePlaylistApi = (data: { name: string; description?: string; coverImgUrl?: string }) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/playlists/`,
    method: 'POST',
    data,
  })
}

export const sysUpdatePlaylistApi = (
  id: number | string | string[],
  data: { name?: string; description?: string; coverImgUrl?: string },
) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/playlists/${id}/`,
    method: 'PATCH',
    data,
  })
}

export const sysPlaylistDetailsApi = (id: number | string | string[]) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/playlists/${id}/`,
    method: 'GET',
  })
}

export const sysExternalPlaylistDetailsApi = (id: number | string | string[]) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/discovery/playlists/${id}/`,
    method: 'GET',
  })
}

export const sysAddPlaylistSongApi = (playlistId: number | string, songId: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/playlists/${playlistId}/songs/`,
    method: 'POST',
    data: { song: songId },
  })
}

export const sysRemovePlaylistSongApi = (playlistId: number | string, songId: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/playlists/${playlistId}/songs/`,
    method: 'DELETE',
    data: { song: songId },
  })
}

export const sysFavoritePlaylistsApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/playlists/favorites/',
    method: 'GET',
  })
}

export const sysToggleFavoritePlaylistApi = (data: {
  source: 'system' | 'netease'
  id: number | string
  name?: string
  description?: string
  coverImgUrl?: string
  playCount?: number
  trackCount?: number
  creatorName?: string
}) => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/playlists/favorite/',
    method: 'POST',
    data,
  })
}

export const sysRecordPlaylistBehaviorApi = (data: {
  playlist: number | string
  behavior_type: 'view' | 'favorite' | 'unfavorite' | 'play'
}) => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/playlist-behaviors/',
    method: 'POST',
    data,
  })
}
