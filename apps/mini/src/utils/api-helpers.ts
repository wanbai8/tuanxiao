import { API_BASE_URL, DEMO_TOKEN, IS_DEMO_MODE, TOKEN_KEY } from '@/config'
import { ApiError } from '@/api/http'
import { goLogin } from '@/utils/auth-guard'

export function toastApiError(e: unknown, fallback = '操作失败') {
  const msg = e instanceof ApiError ? e.message : fallback
  uni.showToast({ title: msg, icon: 'none', duration: 2500 })
}

/** 将后端返回的下载地址统一为当前 API 根路径 */
export function resolveDownloadUrl(url: string): string {
  if (!url) return API_BASE_URL
  if (url.startsWith('/')) {
    return `${API_BASE_URL.replace(/\/$/, '')}${url}`
  }
  try {
    const parsed = new URL(url)
    const base = new URL(API_BASE_URL)
    return `${base.origin}${parsed.pathname}${parsed.search}`
  } catch {
    return url
  }
}

export async function downloadOrCopy(url: string, filename: string) {
  const token = (IS_DEMO_MODE ? DEMO_TOKEN : uni.getStorageSync(TOKEN_KEY)) as string
  if (!token) {
    goLogin()
    return
  }

  const fullUrl = resolveDownloadUrl(url)

  uni.downloadFile({
    url: fullUrl,
    header: {
      Authorization: `Bearer ${token}`,
    },
    success: (res) => {
      if (res.statusCode === 401) {
        goLogin()
        uni.showToast({ title: '登录已失效，请重新登录', icon: 'none' })
        return
      }
      if (res.statusCode !== 200) {
        uni.showToast({ title: `下载失败 (${res.statusCode})`, icon: 'none' })
        return
      }
      uni.openDocument({
        filePath: res.tempFilePath,
        showMenu: true,
        fileType: filename.endsWith('.csv') ? 'csv' : 'xlsx',
        fail: () => {
          uni.showModal({
            title: '导出完成',
            content: `文件已下载：${filename}。可在预览界面转发或保存。`,
            showCancel: false,
          })
        },
      })
    },
    fail: () => {
      uni.showToast({ title: '下载失败，请检查网络', icon: 'none' })
    },
  })
}
