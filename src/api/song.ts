import request from '../utils/request'

//获取音频的url
export const songUrlApi = (id: number, level: string = 'higher') => {
  return request({
    url: `/song/url/v1?id=${id}&level=${level}`,
    method: 'GET',
  })
}

// 获取歌曲歌词
export const lyricApi = (id: number) => {
  return request({
    url: `/lyric?id=${id}`,
    method: 'GET',
  })
}

//下载歌曲
export const songDownLoadApi = (id: number) => {
  return request({
    url: `/song/download/url?id=${id}&br=320000`,
    method: 'GET',
  })
}

// ==== 本地系统歌曲 API ====
export const sysSongListApi = (params: { keywords?: string | string[]; offset?: number; limit?: number } = {}) => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/songs/',
    method: 'GET',
    params,
  })
}

export const sysHotSongsApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/songs/hot/',
    method: 'GET',
  })
}

export const sysSongUrlApi = (id: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/songs/${id}/url/`,
    method: 'GET',
  })
}

export const sysLyricApi = (id: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/songs/${id}/lyric/`,
    method: 'GET',
  })
}

export const sysNeteaseSongUrlApi = (id: number | string, level: string = 'exhigh') => {
  return request({
    baseURL: '/',
    url: `sys-api/music/songs/netease/${id}/url/`,
    method: 'GET',
    params: { level },
  })
}

export const sysNeteaseLyricApi = (id: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/songs/netease/${id}/lyric/`,
    method: 'GET',
  })
}

export const sysSimilarSongsApi = (id: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/songs/${id}/similar/`,
    method: 'GET',
  })
}

export const sysToggleLikeSongApi = (id: number | string) => {
  return request({
    baseURL: '/',
    url: `sys-api/music/songs/${id}/like/`,
    method: 'POST',
  })
}

export const sysRecordBehaviorApi = (data: {
  song: number | string
  behavior_type: 'play' | 'complete' | 'skip' | 'like' | 'unlike' | 'mv_view'
  progress_ms?: number
  duration_ms?: number
}) => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/behaviors/',
    method: 'POST',
    data,
  })
}

export const sysDailySongsApi = () => {
  return request({
    baseURL: '/',
    url: 'sys-api/music/recommend/songs/',
    method: 'GET',
  })
}
