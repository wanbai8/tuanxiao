<template>
  <view class="page">
    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <template v-else-if="product">
      <view class="hero card">
        <swiper
          v-if="displayImages.length > 1"
          class="hero-swiper"
          circular
          indicator-dots
          indicator-color="rgba(255,255,255,0.45)"
          indicator-active-color="#ffffff"
        >
          <swiper-item v-for="(url, idx) in displayImages" :key="url">
            <image
              class="hero-cover"
              :src="url"
              mode="aspectFill"
              @tap="previewImages(idx)"
            />
          </swiper-item>
        </swiper>
        <image
          v-else-if="displayImages.length === 1"
          class="hero-cover"
          :src="displayImages[0]"
          mode="aspectFill"
          @tap="previewImages(0)"
        />
        <view class="hero-top">
          <text class="name">{{ product.canonical_name }}</text>
          <view class="status-tag" :class="product.status">
            <text>{{ productStatusLabel(product.status) }}</text>
          </view>
        </view>
        <text v-if="product.short_desc" class="desc">{{ product.short_desc }}</text>
        <view class="price-row">
          <text class="price">¥{{ formatPrice(product.unit_price) }}</text>
          <text class="unit">/ {{ product.unit }}</text>
          <text v-if="product.spec" class="spec">{{ product.spec }}</text>
        </view>
        <view class="stats-row">
          <text>累计发布 {{ product.publish_count }} 次</text>
          <text v-if="product.last_published_at">
            · 最近 {{ formatDateTime(product.last_published_at) }}
          </text>
        </view>
        <view class="hero-actions">
          <button class="btn-outline" size="mini" @tap="goEdit">编辑</button>
          <button class="btn-primary mini-btn" size="mini" @tap="showPublish = true">
            开团发布
          </button>
        </view>
      </view>

      <view v-if="product.detail" class="section-head">
        <text class="section-title">产品介绍</text>
      </view>
      <view v-if="product.detail" class="intro-card card">
        <text class="intro-text">{{ product.detail }}</text>
      </view>

      <view class="section-head">
        <text class="section-title">解析别名</text>
      </view>
      <view class="alias-card card">
        <view class="alias-form">
          <input
            v-model="newAlias"
            class="alias-input"
            placeholder="添加群聊常用叫法"
            confirm-type="done"
            @confirm="handleAddAlias"
          />
          <button class="alias-btn btn-primary" size="mini" @tap="handleAddAlias">添加</button>
        </view>
        <text class="alias-hint">接龙解析时可用别名匹配到此产品</text>
      </view>

      <view class="section-head">
        <text class="section-title">发布记录</text>
      </view>

      <view v-if="listings.length" class="listing-list">
        <view v-for="item in listings" :key="item.id" class="listing-card card">
          <view class="listing-top">
            <text class="listing-seq">第 {{ item.publish_seq }} 次</text>
            <view class="listing-status" :class="item.status">
              {{ listingStatusLabel(item.status) }}
            </view>
          </view>
          <view class="listing-meta">
            <text>单价 ¥{{ formatPrice(item.list_price) }}</text>
            <text v-if="item.max_total_qty != null"> · 上限 {{ item.max_total_qty }}</text>
            <text> · 已售 {{ item.sold_qty }}</text>
          </view>
          <text v-if="item.published_at" class="listing-time">
            发布于 {{ formatDateTime(item.published_at) }}
          </text>
          <text v-if="item.announcement" class="listing-announce">{{ item.announcement }}</text>
          <button
            v-if="item.status === 'active'"
            class="close-btn"
            size="mini"
            @tap="handleCloseListing(item.id)"
          >
            截单
          </button>
        </view>
      </view>

      <view v-else class="empty-list card">
        <text class="text-secondary">暂无发布记录，点击「开团发布」开始</text>
      </view>
    </template>

    <view v-if="showPublish" class="modal-mask" @tap="showPublish = false">
      <view class="modal card" @tap.stop>
        <text class="modal-title">开团发布</text>
        <view class="modal-field">
          <text class="modal-label">本轮单价（元）</text>
          <input v-model="publishForm.list_price" class="modal-input" type="digit" />
        </view>
        <view class="modal-field">
          <text class="modal-label">总量上限</text>
          <input
            v-model="publishForm.max_total_qty"
            class="modal-input"
            type="number"
            placeholder="留空不限"
          />
        </view>
        <view class="modal-field">
          <text class="modal-label">单人限购</text>
          <input
            v-model="publishForm.max_qty_per_user"
            class="modal-input"
            type="number"
            placeholder="留空不限"
          />
        </view>
        <view class="modal-field">
          <text class="modal-label">发布群</text>
          <picker :range="chatNames" :value="chatIndex" @change="onChatChange">
            <view class="picker-value">{{ chatNames[chatIndex] || '全部订阅群' }} ▼</view>
          </picker>
        </view>
        <view class="modal-field">
          <text class="modal-label">开团公告</text>
          <textarea
            v-model="publishForm.announcement"
            class="modal-textarea"
            placeholder="可选"
            :maxlength="500"
          />
        </view>
        <view class="modal-actions">
          <button class="modal-cancel" @tap="showPublish = false">取消</button>
          <button class="modal-confirm btn-primary" :loading="publishing" @tap="handlePublish">
            确认发布
          </button>
        </view>
      </view>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import {
  addProductAlias,
  closeCatalogListing,
  createCatalogListing,
  fetchCatalogListings,
  fetchCatalogProduct,
} from '@/api/catalog'
import { fetchSubscriptions } from '@/api/subscription'
import { toastApiError } from '@/utils/api-helpers'
import type {
  CatalogListing,
  CatalogListingStatus,
  CatalogProduct,
  CatalogProductStatus,
  Subscription,
} from '@/types/business'
import { formatDateTime } from '@/utils/date'

const productId = ref('')
const loading = ref(true)
const product = ref<CatalogProduct | null>(null)
const listings = ref<CatalogListing[]>([])
const subscriptions = ref<Subscription[]>([])
const newAlias = ref('')
const showPublish = ref(false)
const publishing = ref(false)

const publishForm = reactive({
  list_price: '',
  max_total_qty: '',
  max_qty_per_user: '',
  chat_id: '',
  announcement: '',
})

const displayImages = computed(() => {
  const p = product.value
  if (!p) return [] as string[]
  const seen = new Set<string>()
  const urls: string[] = []
  const add = (url?: string | null) => {
    const u = (url || '').trim()
    if (!u || seen.has(u)) return
    seen.add(u)
    urls.push(u)
  }
  add(p.cover_image)
  for (const url of p.images || []) add(url)
  return urls
})

const chatNames = computed(() => ['全部订阅群', ...subscriptions.value.map((s) => s.name)])
const chatIndex = computed(() => {
  if (!publishForm.chat_id) return 0
  const idx = subscriptions.value.findIndex((s) => s.chat_id === publishForm.chat_id)
  return idx >= 0 ? idx + 1 : 0
})

onLoad((query) => {
  productId.value = String(query?.id || '')
})

onShow(() => {
  if (productId.value) loadData()
})

async function loadData() {
  loading.value = true
  try {
    const [p, ls, subs] = await Promise.all([
      fetchCatalogProduct(productId.value),
      fetchCatalogListings(productId.value),
      fetchSubscriptions(),
    ])
    product.value = p
    listings.value = ls
    subscriptions.value = subs
    publishForm.list_price = String(p.unit_price ?? '')
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    loading.value = false
  }
}

function productStatusLabel(status: CatalogProductStatus) {
  const map: Record<CatalogProductStatus, string> = {
    draft: '草稿',
    active: '在售',
    off_shelf: '下架',
    archived: '归档',
  }
  return map[status] || status
}

function listingStatusLabel(status: CatalogListingStatus) {
  const map: Record<CatalogListingStatus, string> = {
    draft: '草稿',
    active: '开团中',
    sold_out: '已满',
    closed: '已截单',
  }
  return map[status] || status
}

function formatPrice(n: number) {
  const v = Number(n)
  if (Number.isNaN(v)) return '0'
  return v % 1 === 0 ? String(v) : v.toFixed(2)
}

function goEdit() {
  uni.navigateTo({ url: `/pages/catalog/edit?id=${productId.value}` })
}

function previewImages(idx: number) {
  const urls = displayImages.value
  if (!urls.length) return
  uni.previewImage({ urls, current: urls[idx] ?? urls[0] })
}

function onChatChange(e: { detail: { value: number } }) {
  const idx = e.detail.value
  if (idx === 0) {
    publishForm.chat_id = ''
  } else {
    publishForm.chat_id = subscriptions.value[idx - 1]?.chat_id || ''
  }
}

async function handleAddAlias() {
  const alias = newAlias.value.trim()
  if (!alias) {
    uni.showToast({ title: '请输入别名', icon: 'none' })
    return
  }
  try {
    await addProductAlias(productId.value, alias)
    newAlias.value = ''
    uni.showToast({ title: '已添加', icon: 'success' })
  } catch (e) {
    toastApiError(e, '添加失败')
  }
}

async function handlePublish() {
  const price = parseFloat(publishForm.list_price)
  if (Number.isNaN(price) || price < 0) {
    uni.showToast({ title: '请填写有效单价', icon: 'none' })
    return
  }
  publishing.value = true
  try {
    const body: Parameters<typeof createCatalogListing>[0] = {
      catalog_id: productId.value,
      list_price: price,
      status: 'active',
      announcement: publishForm.announcement.trim(),
    }
    if (publishForm.chat_id) body.chat_id = publishForm.chat_id
    const maxTotal = publishForm.max_total_qty.trim()
    if (maxTotal) body.max_total_qty = parseInt(maxTotal, 10)
    const maxUser = publishForm.max_qty_per_user.trim()
    if (maxUser) body.max_qty_per_user = parseInt(maxUser, 10)

    await createCatalogListing(body)
    showPublish.value = false
    uni.showToast({ title: '已发布', icon: 'success' })
    await loadData()
  } catch (e) {
    toastApiError(e, '发布失败')
  } finally {
    publishing.value = false
  }
}

function handleCloseListing(id: string) {
  uni.showModal({
    title: '截单',
    content: '确定结束本轮接单？',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await closeCatalogListing(id)
        uni.showToast({ title: '已截单', icon: 'success' })
        listings.value = await fetchCatalogListings(productId.value)
        product.value = await fetchCatalogProduct(productId.value)
      } catch (e) {
        toastApiError(e, '操作失败')
      }
    },
  })
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 48rpx;
}

.loading-wrap {
  padding: 48rpx;
  text-align: center;
}

.hero {
  padding: 28rpx;
}

.hero-swiper {
  width: 100%;
  height: 320rpx;
  margin-bottom: 20rpx;
  border-radius: 12rpx;
  overflow: hidden;
}

.hero-cover {
  width: 100%;
  height: 320rpx;
  border-radius: 12rpx;
  margin-bottom: 20rpx;
  background: $color-bg;
}

.intro-card {
  padding: 28rpx;
  margin-bottom: 8rpx;
}

.intro-text {
  font-size: 28rpx;
  line-height: 1.75;
  color: $color-text;
  white-space: pre-wrap;
  word-break: break-word;
}

.hero-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16rpx;
}

.name {
  flex: 1;
  font-size: 34rpx;
  font-weight: 700;
  color: $color-text;
}

.status-tag {
  padding: 4rpx 12rpx;
  border-radius: 8rpx;
  font-size: 22rpx;

  &.active {
    background: #e8f7ee;
    color: $color-wechat;
  }

  &.draft {
    background: #f0f0f0;
    color: $color-text-secondary;
  }

  &.off_shelf,
  &.archived {
    background: #fff0f0;
    color: $color-danger;
  }
}

.desc {
  display: block;
  margin-top: 12rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
}

.price-row {
  margin-top: 16rpx;
  display: flex;
  align-items: baseline;
  gap: 8rpx;
}

.price {
  font-size: 40rpx;
  font-weight: 700;
  color: $color-primary;
}

.unit,
.spec {
  font-size: 24rpx;
  color: $color-text-secondary;
}

.stats-row {
  margin-top: 12rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.hero-actions {
  margin-top: 24rpx;
  display: flex;
  gap: 16rpx;
}

.btn-outline {
  flex: 1;
  height: 64rpx;
  line-height: 64rpx;
  font-size: 26rpx;
  background: #fff;
  border: 1rpx solid $color-border;
  color: $color-text;

  &::after {
    border: none;
  }
}

.mini-btn {
  flex: 1;
  height: 64rpx;
  line-height: 64rpx;
  font-size: 26rpx;
}

.section-head {
  margin: 28rpx 0 16rpx;
  padding: 0 8rpx;
}

.alias-card {
  padding: 24rpx;
}

.alias-form {
  display: flex;
  gap: 16rpx;
  align-items: center;
}

.alias-input {
  flex: 1;
  height: 64rpx;
  padding: 0 16rpx;
  background: $color-bg;
  border-radius: 8rpx;
  font-size: 28rpx;
}

.alias-btn {
  flex-shrink: 0;
}

.alias-hint {
  display: block;
  margin-top: 12rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.listing-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.listing-card {
  padding: 24rpx;
  position: relative;
}

.listing-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.listing-seq {
  font-size: 28rpx;
  font-weight: 600;
}

.listing-status {
  font-size: 22rpx;
  padding: 4rpx 12rpx;
  border-radius: 8rpx;

  &.active {
    background: $color-primary-light;
    color: $color-primary;
  }

  &.closed,
  &.sold_out {
    background: #f0f0f0;
    color: $color-text-secondary;
  }
}

.listing-meta,
.listing-time {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.listing-announce {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text;
}

.close-btn {
  margin-top: 16rpx;
  font-size: 24rpx;
  color: $color-danger;
  background: transparent;
  border: 1rpx solid $color-danger;

  &::after {
    border: none;
  }
}

.empty-list {
  padding: 32rpx;
  text-align: center;
}

.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: flex-end;
  z-index: 100;
}

.modal {
  width: 100%;
  padding: 32rpx 28rpx;
  padding-bottom: calc(32rpx + env(safe-area-inset-bottom));
  border-radius: 24rpx 24rpx 0 0;
}

.modal-title {
  display: block;
  font-size: 32rpx;
  font-weight: 600;
  margin-bottom: 24rpx;
}

.modal-field {
  margin-bottom: 20rpx;
}

.modal-label {
  display: block;
  font-size: 24rpx;
  color: $color-text-secondary;
  margin-bottom: 8rpx;
}

.modal-input,
.picker-value,
.modal-textarea {
  width: 100%;
  font-size: 28rpx;
  color: $color-text;
}

.modal-textarea {
  min-height: 100rpx;
  padding: 12rpx;
  background: $color-bg;
  border-radius: 8rpx;
}

.modal-actions {
  margin-top: 24rpx;
  display: flex;
  gap: 16rpx;
}

.modal-cancel,
.modal-confirm {
  flex: 1;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
}

.modal-cancel {
  background: $color-bg;
  color: $color-text;

  &::after {
    border: none;
  }
}
</style>
