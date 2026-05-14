import request from '../utils/request'

//详细搜索
// 1: 单曲, 10: 专辑, 100: 歌手, 1000: 歌单, 1002: 用户
export const searchApi = (
  keywords: string | string[],
  type: number,
  offset: number,
  limit: number = 30,
) => {
  return request({
    url: `/cloudsearch?keywords=${keywords}&type=${type}&offset=${offset}&limit=${limit}`,
    method: 'GET',
  })
}

// 热搜
export const hotSearchApi = () => {
  return request({
    url: `/search/hot/detail`,
    method: 'GET',
  })
}

// 本地系统歌曲搜索，返回结构对齐网易云 cloudsearch 的 result.songs
export const sysSearchSongsApi = (
  keywords: string | string[],
  offset: number,
  limit: number = 30,
) => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/songs/',
    method: 'GET',
    params: {
      keywords,
      offset,
      limit,
    },
  })
}
