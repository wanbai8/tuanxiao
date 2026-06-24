import { API_BASE_URL, DEMO_TOKEN, IS_DEMO_MODE, TOKEN_KEY } from '@/config'

export interface UploadImageResult {
  image_url: string
  filename: string
}

export function uploadImage(filePath: string): Promise<UploadImageResult> {
  const token = (IS_DEMO_MODE ? DEMO_TOKEN : uni.getStorageSync(TOKEN_KEY)) as string
  return new Promise((resolve, reject) => {
    uni.uploadFile({
      url: `${API_BASE_URL}/api/v1/uploads/image`,
      filePath,
      name: 'file',
      header: token ? { Authorization: `Bearer ${token}` } : {},
      success: (res) => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          try {
            resolve(JSON.parse(res.data as string) as UploadImageResult)
          } catch {
            reject(new Error('上传响应解析失败'))
          }
          return
        }
        reject(new Error(`上传失败 (${res.statusCode})`))
      },
      fail: () => reject(new Error('图片上传失败')),
    })
  })
}
