<template>
  <view class="page">
    <view class="toolbar card">
      <view class="toolbar-head">
        <text class="toolbar-title">我的产品</text>
        <text class="toolbar-count">{{ products.length }}</text>
      </view>
      <button class="btn-add btn-primary" @tap="goCreate">+ 新建</button>
    </view>

    <view class="sync-card card">
      <view class="sync-row">
        <view class="sync-text">
          <text class="sync-title">群公告自动同步</text>
          <text class="sync-desc">开启后，新开团公告自动入库并生成发布记录</text>
        </view>
        <switch
          :checked="syncSettings.enabled"
          color="#07c160"
          :disabled="syncLoading || syncRunning"
          @change="onSyncToggle"
        />
      </view>
      <view class="sync-meta">
        <text class="sync-meta-text" @tap="goSyncLogs">{{ syncStatusText }}</text>
        <button
          class="btn-sync"
          size="mini"
          :loading="syncRunning"
          :disabled="syncRunning"
          @tap="runSyncNow"
        >
          立即同步
        </button>
      </view>
    </view>

    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="products.length" class="product-grid">
      <view
        v-for="item in products"
        :key="item.id"
        class="product-tile card"
        @tap="goDetail(item.id)"
      >
        <view class="cover-wrap">
          <image
            v-if="item.cover_image"
            class="cover-img"
            :src="item.cover_image"
            mode="aspectFill"
          />
          <view v-else class="cover-placeholder">
            <text class="cover-letter">{{ item.canonical_name.slice(0, 1) }}</text>
          </view>
          <view class="status-tag" :class="item.status">
            {{ statusLabel(item.status) }}
          </view>
        </view>
        <view class="tile-body">
          <text class="product-name">{{ item.canonical_name }}</text>
          <text class="publish-time">{{ formatPublished(item.last_published_at) }}</text>
          <view class="price-row">
            <text class="price">¥{{ formatPrice(item.unit_price) }}</text>
            <text class="unit">/{{ item.unit || '份' }}</text>
          </view>
        </view>
      </view>
    </view>

    <view v-else class="empty card">
      <text class="empty-title">还没有产品</text>
      <text class="empty-desc">创建产品后可用于接龙解析匹配与开团发布</text>
      <button class="empty-btn btn-primary" @tap="goCreate">创建第一个产品</button>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import {
  fetchCatalogProducts,
  fetchCatalogSyncSettings,
  runCatalogSync,
  updateCatalogSyncSettings,
} from '@/api/catalog'
import { toastApiError } from '@/utils/api-helpers'
import type { CatalogProduct, CatalogProductStatus, CatalogSyncSettings } from '@/types/business'
import { formatShortDate } from '@/utils/date'

const loading = ref(true)
const products = ref<CatalogProduct[]>([])
const syncSettings = ref<CatalogSyncSettings>({ enabled: false })
const syncLoading = ref(false)
const syncRunning = ref(false)

const syncStatusText = computed(() => {
  const s = syncSettings.value
  if (!s.last_run_at) {
    return s.enabled ? '已开启，等待首次同步' : '未开启自动同步'
  }
  const when = formatShortDate(s.last_run_at)
  const sum = s.last_summary
  if (!sum) return `上次同步：${when}`
  const parts: string[] = []
  if (sum.created) parts.push(`新增${sum.created}`)
  if (sum.updated) parts.push(`更新${sum.updated}`)
  if (sum.unchanged) parts.push(`一致${sum.unchanged}`)
  if (sum.listings) parts.push(`发布${sum.listings}`)
  const detail = parts.length ? ` · ${parts.join(' ')}` : ''
  return `上次同步：${when}${detail}`
})

onShow(() => loadData())

onPullDownRefresh(async () => {
  try {
    await loadData(true)
  } finally {
    uni.stopPullDownRefresh()
  }
})

async function loadData(silent = false) {
  if (!silent) loading.value = true
  try {
    const [list, settings] = await Promise.all([
      fetchCatalogProducts(),
      fetchCatalogSyncSettings(),
    ])
    products.value = list
    syncSettings.value = settings
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!silent) loading.value = false
  }
}

async function onSyncToggle(e: { detail: { value: boolean } }) {
  const next = Boolean(e.detail.value)
  if (next && !syncSettings.value.enabled) {
    const ok = await new Promise<boolean>((resolve) => {
      uni.showModal({
        title: '开启自动同步',
        content: '将根据群开团公告自动创建/更新产品并生成发布记录，是否开启？',
        success: (res) => resolve(Boolean(res.confirm)),
      })
    })
    if (!ok) {
      syncSettings.value = { ...syncSettings.value, enabled: false }
      return
    }
  }
  syncLoading.value = true
  try {
    syncSettings.value = await updateCatalogSyncSettings(next)
    if (next) {
      uni.showToast({ title: '已开启，正在回填近期公告', icon: 'none' })
      await loadData(true)
    } else {
      uni.showToast({ title: '已关闭自动同步', icon: 'none' })
    }
  } catch (err) {
    syncSettings.value = { ...syncSettings.value, enabled: !next }
    toastApiError(err, '设置失败')
  } finally {
    syncLoading.value = false
  }
}

async function runSyncNow() {
  syncRunning.value = true
  try {
    const result = await runCatalogSync()
    const parts: string[] = []
    if (result.products_created) parts.push(`新增${result.products_created}`)
    if (result.products_updated) parts.push(`更新${result.products_updated}`)
    if (result.products_unchanged) parts.push(`一致${result.products_unchanged}`)
    if (result.listings_created) parts.push(`发布${result.listings_created}`)
    const msg = parts.length ? parts.join('，') : '暂无新公告'
    uni.showToast({ title: msg, icon: 'none', duration: 2500 })
    await loadData(true)
  } catch (e) {
    toastApiError(e, '同步失败')
  } finally {
    syncRunning.value = false
  }
}

function statusLabel(status: CatalogProductStatus) {
  const map: Record<CatalogProductStatus, string> = {
    draft: '草稿',
    active: '在售',
    off_shelf: '下架',
    archived: '归档',
  }
  return map[status] || status
}

function formatPrice(n: number) {
  const v = Number(n)
  if (Number.isNaN(v)) return '0'
  return v % 1 === 0 ? String(v) : v.toFixed(2)
}

function formatPublished(iso: string | null) {
  if (!iso) return '未发布'
  return formatShortDate(iso)
}

function goCreate() {
  uni.showActionSheet({
    itemList: ['从群聊新增', '手动新增'],
    success: (res) => {
      if (res.tapIndex === 0) {
        uni.navigateTo({ url: '/pages/catalog/from-chat' })
      } else {
        uni.navigateTo({ url: '/pages/catalog/edit' })
      }
    },
  })
}

function goDetail(id: string) {
  uni.navigateTo({ url: `/pages/catalog/detail?id=${id}` })
}

function goSyncLogs() {
  uni.navigateTo({ url: '/pages/catalog/sync-logs' })
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24rpx 28rpx;
  margin-bottom: 20rpx;
}

.toolbar-head {
  display: flex;
  align-items: baseline;
  gap: 12rpx;
}

.toolbar-title {
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.toolbar-count {
  font-size: 26rpx;
  color: $color-text-secondary;
}

.btn-add {
  margin: 0;
  padding: 0 28rpx;
  height: 64rpx;
  line-height: 64rpx;
  font-size: 26rpx;
  border-radius: 999rpx;
}

.sync-card {
  padding: 24rpx 28rpx;
  margin-bottom: 20rpx;
}

.sync-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20rpx;
}

.sync-text {
  flex: 1;
  min-width: 0;
}

.sync-title {
  display: block;
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;
}

.sync-desc {
  display: block;
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
  line-height: 1.4;
}

.sync-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16rpx;
  gap: 16rpx;
}

.sync-meta-text {
  flex: 1;
  font-size: 22rpx;
  color: $color-text-secondary;
  text-decoration: underline;
}

.btn-sync {
  margin: 0;
  font-size: 22rpx;
}

.loading-wrap {
  padding: 48rpx;
  text-align: center;
}

.product-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16rpx;
}

.product-tile {
  overflow: hidden;
  padding: 0;

  &:active {
    opacity: 0.92;
    transform: scale(0.98);
  }
}

.cover-wrap {
  position: relative;
  width: 100%;
  padding-top: 100%;
  background: $color-bg;
}

.cover-img,
.cover-placeholder {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.cover-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(145deg, $color-primary-light, #fff);
}

.cover-letter {
  font-size: 40rpx;
  font-weight: 700;
  color: $color-primary;
}

.status-tag {
  position: absolute;
  left: 8rpx;
  top: 8rpx;
  padding: 2rpx 10rpx;
  border-radius: 6rpx;
  font-size: 18rpx;
  line-height: 1.4;
  background: rgba(255, 255, 255, 0.92);

  &.active {
    color: $color-wechat;
  }

  &.draft {
    color: $color-text-secondary;
  }

  &.off_shelf,
  &.archived {
    color: $color-danger;
  }
}

.tile-body {
  padding: 12rpx 10rpx 14rpx;
}

.product-name {
  display: block;
  font-size: 24rpx;
  font-weight: 600;
  color: $color-text;
  line-height: 1.35;
  max-height: 64rpx;
  overflow: hidden;
  word-break: break-all;
}

.publish-time {
  display: block;
  margin-top: 4rpx;
  font-size: 20rpx;
  color: $color-text-secondary;
  line-height: 1.3;
}

.price-row {
  margin-top: 8rpx;
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 2rpx;
}

.price {
  font-size: 26rpx;
  font-weight: 700;
  color: $color-primary;
}

.unit {
  font-size: 20rpx;
  color: $color-text-secondary;
}

.empty {
  margin-top: 24rpx;
  padding: 64rpx 48rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.empty-title {
  font-size: 30rpx;
  font-weight: 600;
}

.empty-desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.empty-btn {
  margin-top: 32rpx;
  width: 280rpx;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
}
</style>
