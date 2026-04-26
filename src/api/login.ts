import request from '../utils/request'

// 获取二维码的 key 值
export const getQRCodeKeyApi = () => {
  return request({
    url: `/login/qr/key?timestamp=${new Date().getTime()}`,
    method: 'GET',
  })
}

// 获取二维码的 base64 编码
export const getQRCodeBaseApi = (key: string) => {
  return request({
    url: `/login/qr/create?key=${key}&qrimg=true&timestamp=${new Date().getTime()}`,
    method: 'GET',
  })
}

// 检测二维码的状态
export const checkQRCodeStateApi = (key: string) => {
  return request({
    url: `/login/qr/check?key=${key}&timestamp=${new Date().getTime()}`,
    method: 'GET',
  })
}

// 发送验证码
export const sendCaptchaApi = (phone: string) => {
  return request({
    url: `/captcha/sent?phone=${phone}`,
    method: 'GET',
  })
}

// 校验验证码
export const checkCaptchaApi = (phone: string, captcha: string) => {
  return request({
    url: `/captcha/verify?phone=${phone}&captcha=${captcha}`,
    method: 'GET',
  })
}

// 手机号登录
export const telLoginApi = (phone: string, captcha: string) => {
  return request({
    url: `/login/cellphone?phone=${phone}&captcha=${captcha}`,
    method: 'GET',
  })
}

// 获取登录状态
export const isLogin = () => {
  return request({
    url: `/login/status`,
    method: 'GET',
  })
}

// 刷新登录状态
export const loginRefresh = () => {
  return request({
    url: `/login/refresh`,
    method: 'GET',
  })
}

// 退出登录
export const logoutApi = () => {
  return request({
    url: `/logout?timestamp=${new Date().getTime()}`,
    method: 'GET',
  })
}

// 获取账号信息(利用cookie)
export const getAccountInfoApi = () => {
  return request({
    url: `/user/account`,
    method: 'GET',
  })
}

// 获取系统账号信息(利用 JWT token)
export const getSysAccountInfoApi = () => {
  return request({
    baseURL: '/', // 强行覆盖全局的 /api 避免被网易云代理拦截
    url: `sys-api/users/me/`,
    method: 'GET',
  })
}

// 系统数据库账号体系登录
export const sysLoginApi = (data: any) => {
  return request({
    baseURL: '/',
    url: `sys-api/users/login/`,
    method: 'POST',
    data
  })
}

// 系统数据库账号注册
export const sysRegisterApi = (data: any) => {
  return request({
    baseURL: '/',
    url: `sys-api/users/register/`,
    method: 'POST',
    data
  })
}

