import request from '../utils/request'

//获取歌手详情
export const singerDetailsApi = (id: number | string | string[]) => {
  return request({
    url: `/artist/detail?id=${id}`,
    method: 'get',
  })
}

// 获取歌手热门单曲50首
export const singerHotSongApi = (id: number | string | string[]) => {
  return request({
    url: `/artist/top/song?id=${id}`,
    method: 'get',
  })
}

// 获取歌手专辑 最多30单
export const singerAlbumApi = (id: number | string | string[]) => {
  return request({
    url: `/artist/album?id=${id}`,
    method: 'get',
  })
}

//获取歌手mv
export const singerMVApi = (id: number | string | string[], offset: number, limit: number) => {
  return request({
    url: `/artist/mv?id=${id}&offset=${offset}&limit=${limit}`,
    method: 'GET',
  })
}

// 收藏歌手
export const singerSubscribeApi = (id: number | string | string[]) => {
  return request({
    url: `/artist/sub?t=1&id=${id}`,
    method: 'GET',
  })
}

// 取消收藏歌手
export const singerUnsubscribeApi = (id: number | string | string[]) => {
  return request({
    url: `/artist/sub?t=0&id=${id}`,
    method: 'GET',
  })
}

// 本地系统歌手详情，后端从网易云数据源拉取并镜像热门歌曲
export const sysSingerDetailsApi = (
  id: number | string | string[],
  params: { mvOffset?: number; mvLimit?: number } = {},
) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/discovery/artists/${id}/`,
    method: 'GET',
    params,
  })
}
