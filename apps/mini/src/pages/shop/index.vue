<template>
  <view class="page">
    <view v-if="!sid && !loading" class="empty card">
      <text class="empty-title">请通过团长分享链接进入</text>
      <text class="empty-desc text-secondary">扫描或点击团长分享的团购链接即可选购今日团品</text>
    </view>

    <view v-else-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <template v-else-if="storefront">
      <view class="header card">
        <image v-if="storefront.shop_avatar" class="avatar" :src="storefront.shop_avatar" mode="aspectFill" />
        <view class="header-meta">
          <text class="shop-name">{{ storefront.shop_name }}</text>
          <text class="shop-date">{{ storefront.date }} 今日开团</text>
        </view>
      </view>

      <view v-if="!storefront.listings.length" class="empty card">
        <text class="text-secondary">今日暂无开团商品</text>
      </view>

      <view v-for="item in storefront.listings" :key="item.id" class="product-card card" @tap="goProduct(item.id)">
        <image class="cover" :src="item.cover_image" mode="aspectFill" />
        <view class="info">
          <text class="name">{{ item.canonical_name }}</text>
          <text v-if="item.short_desc" class="desc text-secondary">{{ item.short_desc }}</text>
          <view class="price-row">
            <text class="price">¥{{ item.list_price }}</text>
            <text class="unit">/ {{ item.unit }}</text>
            <text v-if="item.max_total_qty != null" class="sold text-secondary">
              已售 {{ item.sold_qty }}/{{ item.max_total_qty }}
            </text>
          </view>
          <view class="qty-row" @tap.stop>
            <button class="qty-btn" size="mini" @tap="changeQty(item, -item.step_qty)">-</button>
            <text class="qty-num">{{ qtyOf(item) }}</text>
            <button class="qty-btn" size="mini" @tap="changeQty(item, item.step_qty)">+</button>
            <button class="detail-btn" size="mini" @tap.stop="goProduct(item.id)">详情</button>
          </view>
        </view>
      </view>

      <view class="footer-bar safe-bottom">
        <view class="footer-summary">
          <text>已选 {{ cartCount }} 件</text>
          <text class="total">¥{{ cartTotal.toFixed(2) }}</text>
        </view>
        <button class="btn-primary checkout-btn" :disabled="!cartCount" @tap="goCheckout">填写信息并下单</button>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import {
  type CartLine,
  type ShopListingItem,
  type ShopStorefront,
  fetchStorefront,
  loadCart,
  saveCart,
  saveStorefrontSid,
} from '@/api/shop'

const sid = ref('')
const loading = ref(true)
const storefront = ref<ShopStorefront | null>(null)
const cart = ref<CartLine[]>([])

const cartCount = computed(() => cart.value.reduce((s, l) => s + l.quantity, 0))
const cartTotal = computed(() =>
  cart.value.reduce((s, l) => s + l.quantity * l.unit_price, 0),
)

function qtyOf(item: ShopListingItem) {
  const line = cart.value.find((l) => l.listing_id === item.id && !l.variant_id)
  return line?.quantity || 0
}

function persistCart() {
  if (sid.value) saveCart(sid.value, cart.value)
}

function changeQty(item: ShopListingItem, delta: number) {
  const idx = cart.value.findIndex((l) => l.listing_id === item.id && !l.variant_id)
  const cur = idx >= 0 ? cart.value[idx].quantity : 0
  const next = Math.max(0, cur + delta)
  if (next < item.min_qty && next > 0) return
  if (next === 0) {
    if (idx >= 0) cart.value.splice(idx, 1)
  } else if (idx >= 0) {
    cart.value[idx].quantity = next
  } else {
    cart.value.push({
      listing_id: item.id,
      quantity: Math.max(item.min_qty, next),
      name: item.canonical_name,
      unit: item.unit,
      unit_price: item.list_price,
    })
  }
  persistCart()
}

function goProduct(listingId: string) {
  uni.navigateTo({ url: `/pages/shop/product?sid=${encodeURIComponent(sid.value)}&listing_id=${listingId}` })
}

function goCheckout() {
  uni.navigateTo({ url: `/pages/shop/checkout?sid=${encodeURIComponent(sid.value)}` })
}

async function load() {
  if (!sid.value) {
    loading.value = false
    return
  }
  loading.value = true
  try {
    saveStorefrontSid(sid.value)
    storefront.value = await fetchStorefront(sid.value)
    cart.value = loadCart(sid.value)
  } catch (e) {
    uni.showToast({ title: (e as Error).message || '加载失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

onLoad((opts) => {
  sid.value = String(opts?.sid || '')
  void load()
})

onShow(() => {
  if (sid.value) cart.value = loadCart(sid.value)
})
</script>

<style lang="scss" scoped>
@use '@/styles/tokens.scss' as *;

.page {
  padding: 24rpx;
  padding-bottom: 200rpx;
}

.header {
  display: flex;
  align-items: center;
  gap: 20rpx;
  padding: 24rpx;
  margin-bottom: 24rpx;
}

.avatar {
  width: 88rpx;
  height: 88rpx;
  border-radius: 50%;
}

.shop-name {
  font-size: 34rpx;
  font-weight: 600;
}

.shop-date {
  font-size: 24rpx;
  color: $color-text-secondary;
  margin-top: 8rpx;
}

.product-card {
  display: flex;
  gap: 20rpx;
  padding: 20rpx;
  margin-bottom: 20rpx;
}

.cover {
  width: 180rpx;
  height: 180rpx;
  border-radius: 12rpx;
  flex-shrink: 0;
}

.info {
  flex: 1;
  min-width: 0;
}

.name {
  font-size: 30rpx;
  font-weight: 600;
}

.desc {
  font-size: 24rpx;
  margin-top: 8rpx;
  display: block;
}

.price-row {
  display: flex;
  align-items: baseline;
  gap: 8rpx;
  margin-top: 12rpx;
}

.price {
  color: $color-danger;
  font-size: 32rpx;
  font-weight: 600;
}

.sold {
  margin-left: auto;
  font-size: 22rpx;
}

.qty-row {
  display: flex;
  align-items: center;
  gap: 16rpx;
  margin-top: 16rpx;
}

.qty-btn {
  min-width: 56rpx;
}

.qty-num {
  min-width: 40rpx;
  text-align: center;
}

.detail-btn {
  margin-left: auto;
  color: $color-primary;
}

.footer-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  background: #fff;
  border-top: 1rpx solid $color-border;
  padding: 20rpx 24rpx;
}

.footer-summary {
  display: flex;
  justify-content: space-between;
  margin-bottom: 16rpx;
  .total {
    color: $color-danger;
    font-weight: 600;
  }
}

.checkout-btn {
  width: 100%;
}

.empty {
  padding: 80rpx 40rpx;
  text-align: center;
}

.empty-title {
  font-size: 32rpx;
  font-weight: 600;
  display: block;
  margin-bottom: 16rpx;
}

.loading-wrap {
  padding: 120rpx;
  text-align: center;
}
</style>
