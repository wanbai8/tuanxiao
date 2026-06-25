<template>
  <view class="page-root">
    <view class="page-body">
      <view v-if="chatSourceHint" class="source-banner card">
        <text class="source-text">已匹配群公告：{{ chatSourceHint }}</text>
      </view>
      <view class="form card">
      <view class="field cover-field">
        <text class="label">封面图</text>
        <view class="cover-row">
          <image
            v-if="form.cover_image"
            class="cover-preview"
            :src="form.cover_image"
            mode="aspectFill"
            @tap="previewImages(0)"
          />
          <view v-else class="cover-placeholder" @tap="pickCover">
            <text>+ 添加封面</text>
          </view>
          <view class="cover-actions">
            <button class="cover-btn" size="mini" @tap="pickCover">上传</button>
            <button v-if="form.cover_image" class="cover-btn danger" size="mini" @tap="clearCover">
              清除
            </button>
          </view>
        </view>
        <scroll-view
          v-if="form.images.length > 1"
          class="gallery-scroll"
          scroll-x
          enable-flex
        >
          <view class="gallery-row">
            <view
              v-for="(url, idx) in form.images"
              :key="url"
              class="gallery-thumb-wrap"
              :class="{ active: url === form.cover_image }"
              @tap="setCover(url, idx)"
            >
              <image class="gallery-thumb" :src="url" mode="aspectFill" />
            </view>
          </view>
        </scroll-view>
        <text v-if="form.images.length > 1" class="gallery-hint">
          共 {{ form.images.length }} 张开团配图，点击可设为封面
        </text>
      </view>
      <view class="field">
        <text class="label required">产品名称</text>
        <input v-model="form.canonical_name" class="input" placeholder="标准品名，用于统计与匹配" />
      </view>
      <view class="field row-field">
        <view class="half">
          <text class="label required">单位</text>
          <input v-model="form.unit" class="input" placeholder="份/斤/件" />
        </view>
        <view class="half">
          <text class="label required">单价（元）</text>
          <input v-model="form.unit_price" class="input" type="digit" placeholder="0" />
        </view>
      </view>
      <view class="field row-field">
        <view class="half">
          <text class="label">规格</text>
          <input v-model="form.spec" class="input" placeholder="如大份、500g" />
        </view>
        <view class="half">
          <text class="label">分类</text>
          <input v-model="form.category" class="input" placeholder="可选" />
        </view>
      </view>
      <view class="field">
        <text class="label">一句话介绍</text>
        <input v-model="form.short_desc" class="input" placeholder="列表卡片展示，建议 20 字内" />
      </view>
      <view class="field">
        <text class="label">产品介绍</text>
        <textarea
          v-model="form.detail"
          class="textarea detail-textarea"
          placeholder="产地、口感、规格说明、取货提示等，团员在详情页可见"
          :maxlength="2000"
          :show-confirm-bar="false"
        />
        <text class="char-count">{{ form.detail.length }}/2000</text>
      </view>
      <view class="field">
        <text class="label">SKU 编码</text>
        <input v-model="form.sku_code" class="input" placeholder="内部编码，可选" />
      </view>
      <view class="field">
        <text class="label">状态</text>
        <picker :range="statusLabels" :value="statusIndex" @change="onStatusChange">
          <view class="picker-value">{{ statusLabels[statusIndex] }} ▼</view>
        </picker>
      </view>
      <view class="field switch-field">
        <text class="label">启用</text>
        <switch :checked="form.enabled" color="#c58e4b" @change="onEnabledChange" />
      </view>
      <view class="field">
        <text class="label">内部备注</text>
        <textarea
          v-model="form.remark"
          class="textarea"
          placeholder="不对团员展示"
          :maxlength="500"
        />
      </view>
      </view>
    </view>

    <view class="footer-float">
      <button
        v-if="isEdit"
        class="refresh-btn btn-outline"
        :loading="refreshing"
        @tap="refreshFromChat"
      >
        从群里重新获取
      </button>
      <button class="save-btn btn-primary" :loading="saving" @tap="handleSave">保存</button>
      <text v-if="isEdit" class="delete-link" @tap="handleDelete">删除产品</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import {
  createCatalogProduct,
  deleteCatalogProduct,
  fetchCatalogProduct,
  previewAnnouncementFromChat,
  updateCatalogProduct,
} from '@/api/catalog'
import { pickAndUploadImage } from '@/api/upload'
import { toastApiError } from '@/utils/api-helpers'
import type { CatalogAnnouncementPreview, CatalogProductStatus } from '@/types/business'

const productId = ref('')
const fromMessageId = ref('')
const isEdit = computed(() => !!productId.value)
const saving = ref(false)
const refreshing = ref(false)
const chatSourceHint = ref('')

const statusOptions: CatalogProductStatus[] = ['active', 'draft', 'off_shelf', 'archived']
const statusLabels = ['在售', '草稿', '下架', '归档']

const form = reactive({
  canonical_name: '',
  unit: '份',
  unit_price: '',
  spec: '',
  category: '',
  short_desc: '',
  detail: '',
  sku_code: '',
  cover_image: '',
  images: [] as string[],
  status: 'active' as CatalogProductStatus,
  enabled: true,
  remark: '',
})

const statusIndex = computed(() =>
  Math.max(0, statusOptions.indexOf(form.status)),
)

onLoad(async (query) => {
  productId.value = String(query?.id || '')
  fromMessageId.value = String(query?.from_message_id || '')
  const presetName = decodeURIComponent(String(query?.canonical_name || '')).trim()
  if (presetName) form.canonical_name = presetName

  if (productId.value) {
    uni.setNavigationBarTitle({ title: '编辑产品' })
    try {
      const p = await fetchCatalogProduct(productId.value)
      applyProduct(p)
    } catch (e) {
      toastApiError(e, '加载失败')
    }
  } else if (fromMessageId.value || presetName) {
    uni.setNavigationBarTitle({ title: '从群聊新增' })
    await loadPreview({
      message_id: fromMessageId.value || undefined,
      canonical_name: presetName || form.canonical_name.trim(),
    })
  } else {
    uni.setNavigationBarTitle({ title: '新建产品' })
  }
})

function applyProduct(p: {
  canonical_name: string
  unit: string
  unit_price: number
  spec: string
  category: string
  short_desc: string
  detail: string
  sku_code: string
  cover_image: string
  images?: string[]
  status: CatalogProductStatus
  enabled: boolean
  remark: string
}) {
  form.canonical_name = p.canonical_name
  form.unit = p.unit || '份'
  form.unit_price = String(p.unit_price ?? '')
  form.spec = p.spec || ''
  form.category = p.category || ''
  form.short_desc = p.short_desc || ''
  form.detail = p.detail || ''
  form.sku_code = p.sku_code || ''
  form.cover_image = p.cover_image || ''
  form.images = [...(p.images || [])]
  form.status = p.status
  form.enabled = p.enabled
  form.remark = p.remark || ''
}

function applyPreview(preview: CatalogAnnouncementPreview) {
  const userName = form.canonical_name.trim()
  if (preview.short_desc) form.short_desc = preview.short_desc
  if (preview.detail) form.detail = preview.detail
  if (preview.spec) form.spec = preview.spec
  if (preview.unit) form.unit = preview.unit
  if (preview.unit_price != null) form.unit_price = String(preview.unit_price)
  if (preview.cover_image) form.cover_image = preview.cover_image
  if (preview.images?.length) {
    form.images = [...preview.images]
    if (!form.cover_image) form.cover_image = preview.images[0]
  }
  if (userName) {
    form.canonical_name = userName
  } else if (preview.canonical_name) {
    form.canonical_name = preview.canonical_name
  }
  const parts = [userName || preview.title, preview.chat_name].filter(Boolean)
  chatSourceHint.value = parts.join(' · ')
  if (preview.message_id) fromMessageId.value = preview.message_id
}

async function loadPreview(params: { message_id?: string; canonical_name?: string }) {
  try {
    uni.showLoading({ title: '匹配公告与配图…', mask: true })
    const preview = await previewAnnouncementFromChat(params)
    if (!preview.found) {
      uni.showToast({ title: '未找到匹配的开团公告', icon: 'none' })
      return
    }
    applyPreview(preview)
  } catch (e) {
    toastApiError(e, '获取失败')
  } finally {
    uni.hideLoading()
  }
}

async function refreshFromChat() {
  const name = form.canonical_name.trim()
  if (!name) {
    uni.showToast({ title: '请先填写产品名称', icon: 'none' })
    return
  }
  refreshing.value = true
  try {
    const preview = await previewAnnouncementFromChat({ canonical_name: name })
    if (!preview.found) {
      uni.showToast({ title: '未找到匹配的开团公告', icon: 'none' })
      return
    }
    const label = [preview.title, preview.chat_name].filter(Boolean).join(' · ')
    uni.showModal({
      title: '从群里重新获取',
      content: `匹配到「${label || name}」，是否覆盖介绍、规格与价格？`,
      success: (res) => {
        if (res.confirm) applyPreview(preview)
      },
    })
  } catch (e) {
    toastApiError(e, '获取失败')
  } finally {
    refreshing.value = false
  }
}

function onStatusChange(e: { detail: { value: number } }) {
  form.status = statusOptions[e.detail.value] || 'active'
}

function onEnabledChange(e: { detail: { value: boolean } }) {
  form.enabled = e.detail.value
}

async function pickCover() {
  try {
    form.cover_image = await pickAndUploadImage()
    uni.showToast({ title: '已上传', icon: 'success' })
  } catch (e) {
    if (e instanceof Error && e.message === '取消选择') return
    uni.showToast({ title: '上传失败', icon: 'none' })
  }
}

function clearCover() {
  form.cover_image = ''
}

function setCover(url: string, idx: number) {
  form.cover_image = url
  previewImages(idx)
}

function previewImages(start = 0) {
  const urls = form.images.length ? form.images : form.cover_image ? [form.cover_image] : []
  if (!urls.length) return
  uni.previewImage({ urls, current: urls[start] || urls[0] })
}

async function handleSave() {
  if (!form.canonical_name.trim()) {
    uni.showToast({ title: '请填写产品名称', icon: 'none' })
    return
  }
  const price = parseFloat(form.unit_price)
  if (Number.isNaN(price) || price < 0) {
    uni.showToast({ title: '请填写有效单价', icon: 'none' })
    return
  }

  saving.value = true
  try {
    const body = {
      canonical_name: form.canonical_name.trim(),
      unit: form.unit.trim() || '份',
      unit_price: price,
      spec: form.spec.trim(),
      category: form.category.trim(),
      short_desc: form.short_desc.trim(),
      detail: form.detail.trim(),
      sku_code: form.sku_code.trim(),
      cover_image: form.cover_image.trim(),
      images: form.images,
      status: form.status,
      enabled: form.enabled,
      remark: form.remark.trim(),
    }
    if (isEdit.value) {
      await updateCatalogProduct(productId.value, body)
    } else {
      const created = await createCatalogProduct(body)
      productId.value = created.id
    }
    uni.showToast({ title: '已保存', icon: 'success' })
    setTimeout(() => {
      if (isEdit.value) {
        uni.navigateBack()
      } else {
        uni.redirectTo({ url: `/pages/catalog/detail?id=${productId.value}` })
      }
    }, 500)
  } catch (e) {
    toastApiError(e, '保存失败')
  } finally {
    saving.value = false
  }
}

function handleDelete() {
  if (!productId.value) return
  uni.showModal({
    title: '删除产品',
    content: '删除后不可恢复，确定继续？',
    confirmColor: '#D81E1E',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await deleteCatalogProduct(productId.value)
        uni.showToast({ title: '已删除', icon: 'success' })
        setTimeout(() => uni.navigateBack({ delta: 2 }), 500)
      } catch (e) {
        toastApiError(e, '删除失败')
      }
    },
  })
}
</script>

<style lang="scss" scoped>

.page-root {
  min-height: 100vh;
  background: $color-bg;
}

.page-body {
  padding: 24rpx;
  padding-bottom: calc(380rpx + env(safe-area-inset-bottom));
}

.source-banner {
  padding: 20rpx 28rpx;
  margin-bottom: 16rpx;
  background: linear-gradient(135deg, rgba(197, 142, 75, 0.12), #fff);
}

.source-text {
  font-size: 24rpx;
  color: $color-primary;
  line-height: 1.5;
}

.form {
  padding: 8rpx 28rpx;
}

.field {
  padding: 24rpx 0;
  border-bottom: 1rpx solid $color-border;

  &:last-child {
    border-bottom: none;
  }
}

.label {
  display: block;
  font-size: 24rpx;
  color: $color-text-secondary;
  margin-bottom: 12rpx;

  &.required::before {
    content: '*';
    color: $color-danger;
    margin-right: 4rpx;
  }
}

.input,
.picker-value,
.textarea {
  font-size: 28rpx;
  color: $color-text;
  width: 100%;
}

.textarea {
  min-height: 120rpx;
}

.detail-textarea {
  min-height: 240rpx;
  line-height: 1.6;
}

.char-count {
  display: block;
  margin-top: 8rpx;
  text-align: right;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.row-field {
  display: flex;
  gap: 24rpx;
}

.half {
  flex: 1;
}

.switch-field {
  display: flex;
  align-items: center;
  justify-content: space-between;

  .label {
    margin-bottom: 0;
  }
}

.cover-row {
  display: flex;
  align-items: center;
  gap: 20rpx;
}

.cover-preview,
.cover-placeholder {
  width: 160rpx;
  height: 160rpx;
  border-radius: 12rpx;
  background: $color-bg;
  flex-shrink: 0;
}

.cover-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24rpx;
  color: $color-text-secondary;
  border: 1rpx dashed $color-border;
}

.cover-actions {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.cover-btn {
  font-size: 24rpx;

  &.danger {
    color: $color-danger;
  }
}

.gallery-scroll {
  margin-top: 16rpx;
  width: 100%;
  white-space: nowrap;
}

.gallery-row {
  display: flex;
  gap: 12rpx;
  padding: 4rpx 0;
}

.gallery-thumb-wrap {
  flex-shrink: 0;
  width: 120rpx;
  height: 120rpx;
  border-radius: 10rpx;
  overflow: hidden;
  border: 2rpx solid transparent;

  &.active {
    border-color: $color-primary;
  }
}

.gallery-thumb {
  width: 100%;
  height: 100%;
}

.gallery-hint {
  display: block;
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.footer-float {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 200;
  padding: 24rpx 32rpx;
  padding-bottom: calc(24rpx + constant(safe-area-inset-bottom));
  padding-bottom: calc(24rpx + env(safe-area-inset-bottom));
  background: #fff;
  border-top: 1rpx solid $color-border;
  box-shadow: 0 -8rpx 32rpx rgba(0, 0, 0, 0.06);
}

.refresh-btn {
  width: 100%;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
  border-radius: 40rpx;
  margin: 0 0 16rpx;
  padding: 0;
  background: #fff;
  color: $color-primary;
  border: 1rpx solid $color-primary;

  &::after {
    border: none;
  }
}

.save-btn {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
  border-radius: 44rpx;
  margin: 0;
  padding: 0;

  &::after {
    border: none;
  }
}

.delete-link {
  display: block;
  text-align: center;
  margin-top: 16rpx;
  padding: 4rpx 0 0;
  font-size: 26rpx;
  color: $color-danger;
  line-height: 1.4;

  &:active {
    opacity: 0.7;
  }
}
</style>
