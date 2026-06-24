/** API 根地址：开发时改成本机或隧道地址 */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8088'

/** 体验版演示：写死 token，所有用户共用同一账号 */
export const DEMO_TOKEN = (import.meta.env.VITE_DEMO_TOKEN as string) || ''
export const IS_DEMO_MODE = !!DEMO_TOKEN

export const TOKEN_KEY = 'tuanxiao_access_token'
export const USER_KEY = 'tuanxiao_user'
/** 曾成功登录过（用于静默 wx-login，退出登录不清除） */
export const REGISTERED_KEY = 'tuanxiao_registered'
