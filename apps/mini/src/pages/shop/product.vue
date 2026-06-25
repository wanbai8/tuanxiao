<template>
  <view class="page">
    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <template v-else-if="detail">
      <view v-if="themes.length > 1" class="theme-tabs">
        <text
          v-for="t in themes"
          :key="t"
          class="theme-tab"
          :class="{ active: theme === t }"
          @tap="theme = t"
        >
          {{ THEME_LABELS[t] || t }}
        </text>
      </view>

      <view class="content card">
        <LayoutBlock
          v-for="(block, idx) in blocks"
          :key="idx"
          :theme="theme"
          :block="block"
          :product="productView"
        />
      </view>

      <view v-if="detail.can_resell" class="resell-bar">
        <button class="resell-btn" @tap="handleResell">帮卖此商品</button>
      </view>

      <view class="footer-bar safe-bottom">
        <view class="qty-row">
          <button class="qty-btn" size="mini" @tap="changeQty(-stepQty)">-</button>
          <text class="qty-num">{{ quantity }}</text>
          <button class="qty-btn" size="mini" @tap="changeQty(stepQty)">+</button>
        </view>
        <button class="btn-primary add-btn" @tap="addToCart">加入今日订单</button>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import LayoutBlock from '@/components/shop/LayoutBlock.vue'
import {
  THEME_LABELS,
  type CartLine,
  type ShopListingDetail,
  fetchListingDetail,
  forkResell,
  loadCart,
  saveCart,
} from '@/api/shop'

const sid = ref('')
const listingId = ref('')
const loading = ref(true)
const detail = ref<ShopListingDetail | null>(null)
const theme = ref('warm_grocery')
const quantity = ref(1)

const themes = computed(() => detail.value?.detail_layout?.themes_available || ['warm_grocery'])
const blocks = computed(() => detail.value?.detail_layout?.blocks || [])
const stepQty = computed(() => detail.value?.listing.step_qty || 1)
const minQty = computed(() => detail.value?.listing.min_qty || 1)

const productView = computed(() => {
  const l = detail.value?.listing
  return {
    canonical_name: l?.canonical_name || '',
    list_price: l?.list_price || 0,
    unit: l?.unit || '份',
    cover_image: l?.cover_image || '',
    short_desc: l?.short_desc || '',
    detail: detail.value?.detail || '',
    images: detail.value?.images || [],
  }
})

function changeQty(delta: number) {
  const next = quantity.value + delta
  if (next >= minQty.value) quantity.value = next
}

function addToCart() {
  if (!detail.value) return
  const item = detail.value.listing
  const cart = loadCart(sid.value)
  const idx = cart.findIndex((l) => l.listing_id === item.id && !l.variant_id)
  if (idx >= 0) cart[idx].quantity += quantity.value
  else {
    cart.push({
      listing_id: item.id,
      quantity: quantity.value,
      name: item.canonical_name,
      unit: item.unit,
      unit_price: item.list_price,
    })
  }
  saveCart(sid.value, cart)
  uni.showToast({ title: '已加入', icon: 'success' })
  setTimeout(() => uni.navigateBack(), 400)
}

async function handleResell() {
  try {
    const res = await forkResell(sid.value, listingId.value)
    uni.navigateTo({
      url: `/pages/resell/setup?catalog_id=${res.child_catalog_id}&name=${encodeURIComponent(res.child_product_name)}`,
    })
  } catch (e) {
    uni.showToast({ title: (e as Error).message || '帮卖失败', icon: 'none' })
  }
}

onLoad(async (opts) => {
  sid.value = String(opts?.sid || '')
  listingId.value = String(opts?.listing_id || '')
  if (!sid.value || !listingId.value) {
    loading.value = false
    return
  }
  try {
    detail.value = await fetchListingDetail(sid.value, listingId.value)
    theme.value = detail.value.detail_layout?.theme || 'warm_grocery'
    quantity.value = detail.value.listing.min_qty || 1
    uni.setNavigationBarTitle({ title: detail.value.listing.canonical_name })
  } catch (e) {
    uni.showToast({ title: (e as Error).message || '加载失败', icon: 'none' })
  } finally {
    loading.value = false
  }
})
</script>

<style lang="scss" scoped>
@use '@/styles/tokens.scss' as *;

.page {
  padding: 24rpx;
  padding-bottom: 180rpx;
}

.theme-tabs {
  display: flex;
  gap: 16rpx;
  margin-bottom: 20rpx;
}

.theme-tab {
  padding: 10rpx 24rpx;
  border-radius: 999rpx;
  background: #fff;
  border: 1rpx solid $color-border;
  font-size: 24rpx;
  &.active {
    background: $color-primary;
    color: #fff;
    border-color: $color-primary;
  }
}

.content {
  padding: 24rpx;
}

.resell-bar {
  margin-top: 20rpx;
}

.resell-btn {
  width: 100%;
  background: #fff;
  color: $color-primary;
  border: 2rpx solid $color-primary;
  border-radius: $radius-button;
}

.footer-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  gap: 20rpx;
  padding: 20rpx 24rpx;
  background: #fff;
  border-top: 1rpx solid $color-border;
}

.qty-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.add-btn {
  flex: 1;
}

.loading-wrap {
  padding: 120rpx;
  text-align: center;
}
</style>
