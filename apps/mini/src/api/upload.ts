import { API_BASE_URL, DEMO_TOKEN, IS_DEMO_MODE, TOKEN_KEY } from '@/config'
import { request } from './http'

export interface UploadImageResult {
  image_url: string
  filename: string
  storage?: 'qiniu' | 'local'
}

export interface QiniuUploadToken {
  token: string
  key: string
  upload_url: string
  public_url: string
}

function extFromPath(filePath: string): string {
  const m = /\.([a-zA-Z0-9]+)$/.exec(filePath)
  return (m ? m[1] : 'jpg').toLowerCase()
}

export function fetchQiniuUploadToken(scope: 'product' | 'catalog' | 'avatar' = 'catalog', fileExt?: string) {
  return request<QiniuUploadToken>('/api/v1/uploads/qiniu-token', {
    method: 'POST',
    data: { fileExt: fileExt ?? '', scope },
    auth: true,
  })
}

async function uploadFileToQiniu(filePath: string, scope: 'product' | 'catalog' | 'avatar'): Promise<string> {
  const ext = extFromPath(filePath)
  const dto = await fetchQiniuUploadToken(scope, ext)
  return new Promise((resolve, reject) => {
    uni.uploadFile({
      url: dto.upload_url,
      filePath,
      name: 'file',
      formData: { token: dto.token, key: dto.key },
      success: (res) => {
        if (res.statusCode === 200 && dto.public_url) {
          resolve(dto.public_url)
          return
        }
        reject(new Error(`七牛上传失败 (${res.statusCode})`))
      },
      fail: () => reject(new Error('七牛上传失败')),
    })
  })
}

/** 优先七牛直传，失败则走后端 /uploads/image */
export async function uploadImage(filePath: string): Promise<UploadImageResult> {
  try {
    const url = await uploadFileToQiniu(filePath, 'catalog')
    return { image_url: url, filename: '', storage: 'qiniu' }
  } catch {
    /* fallback */
  }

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

export function pickAndUploadImage(): Promise<string> {
  return new Promise((resolve, reject) => {
    uni.chooseImage({
      count: 1,
      sizeType: ['compressed'],
      sourceType: ['album', 'camera'],
      success: async (res) => {
        const path = res.tempFilePaths[0]
        if (!path) {
          reject(new Error('未选择图片'))
          return
        }
        try {
          const out = await uploadImage(path)
          resolve(out.image_url)
        } catch (e) {
          reject(e)
        }
      },
      fail: () => reject(new Error('取消选择')),
    })
  })
}
