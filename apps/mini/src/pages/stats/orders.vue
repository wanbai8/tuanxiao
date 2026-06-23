<template>
  <view class="page">
    <view v-if="statsStale" class="stale-banner">
      <text class="stale-text">统计表已过期，请重新生成</text>
      <button class="stale-btn" :loading="regenerating" @tap="handleRegenerate">重新生成</button>
    </view>

    <view class="filter-bar card">
      <scroll-view scroll-x class="chips-scroll" :show-scrollbar="false">
        <view class="chips">
          <view
            v-for="chip in chatChips"
            :key="chip.id"
            class="chip"
            :class="{ active: selectedChatIds.includes(chip.id) }"
            @tap="toggleChat(chip.id)"
          >
            <text>{{ chip.label }}</text>
            <text
              v-if="selectedChatIds.includes(chip.id)"
              class="chip-close"
              @tap.stop="removeChat(chip.id)"
            >×</text>
          </view>
        </view>
      </scroll-view>
      <view class="filter-meta">
        <text class="date-text">{{ from }} 至 {{ to }}</text>
        <picker
          mode="selector"
          :range="productOptions"
          :value="productIndex"
          @change="onProductChange"
        >
          <view class="product-picker">
            <text>{{ productLabel }}</text>
            <text class="picker-arrow">▼</text>
          </view>
        </picker>
      </view>
      <text class="count-text">共 {{ total }} 条</text>
    </view>

    <view v-if="loading" class="state-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="!orders.length" class="state-wrap card">
      <text class="empty-text">暂无订单明细</text>
      <text class="empty-hint">可调整筛选条件，或点击右下角补录</text>
    </view>

    <view v-else class="list">
      <view
        v-for="item in orders"
        :key="item.id"
        class="order-card card"
        @tap="openEdit(item)"
      >
        <view class="order-head">
          <text class="order-time">{{ formatTime(item.message_at) }}</text>
          <text class="order-nick">{{ item.buyer_nickname }}</text>
          <view v-if="item.is_manual" class="manual-tag">补录</view>
        </view>
        <view class="order-body">
          <view class="product-tag">
            <text>{{ item.product_name }}</text>
            <text class="qty">{{ item.quantity }}{{ item.unit }}</text>
          </view>
          <view class="confidence" :class="item.confidence">
            <text>{{ confidenceLabel(item.confidence) }}</text>
          </view>
        </view>
        <view class="quote-block">
          <text class="quote">「{{ item.raw_text }}」</text>
        </view>
        <view class="order-actions" @tap.stop>
          <text class="action-edit" @tap="openEdit(item)">编辑</text>
          <text class="action-delete" @tap="confirmDelete(item)">删除</text>
        </view>
      </view>
    </view>

    <view class="fab" @tap="openCreate">
      <text class="fab-icon">+</text>
      <text class="fab-label">补录</text>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import { fetchSubscriptions } from '@/api/subscription'
import {
  deleteOrderLine,
  fetchOrderLines,
  regenerateStats,
} from '@/api/stats'
import { useStatsFilterStore } from '@/stores/stats-filter'
import type { OrderLine } from '@/types/business'
import { pad2 } from '@/utils/date'

const statsFilter = useStatsFilterStore()

const loading = ref(true)
const regenerating = ref(false)
const orders = ref<OrderLine[]>([])
const total = ref(0)
const statsStale = ref(false)
const selectedChatIds = ref<string[]>([])
const from = ref(statsFilter.from)
const to = ref(statsFilter.to)
const product = ref(statsFilter.product)
const productOptions = ref<string[]>(['全部商品'])
const chatChips = ref<{ id: string; label: string }[]>([])

const productIndex = computed(() => {
  const idx = productOptions.value.indexOf(product.value || '全部商品')
  return idx >= 0 ? idx : 0
})

const productLabel = computed(() => product.value || '全部商品')

onLoad((query) => {
  if (query?.product) {
    product.value = decodeURIComponent(String(query.product))
    statsFilter.setProduct(product.value)
  }
  selectedChatIds.value = [...statsFilter.chatIds]
  from.value = statsFilter.from
  to.value = statsFilter.to
  statsStale.value = statsFilter.statsStale
})

onShow(() => {
  initChips()
  loadOrders()
})

async function initChips() {
  const subs = await fetchSubscriptions()
  chatChips.value = subs.map((s) => ({
    id: s.chat_id,
    label: shortName(s.name),
  }))
  if (!selectedChatIds.value.length) {
    selectedChatIds.value = subs.map((s) => s.chat_id)
  }
}

async function loadOrders() {
  loading.value = true
  try {
    const res = await fetchOrderLines({
      chat_ids: selectedChatIds.value,
      from: from.value,
      to: to.value,
      product: product.value || undefined,
    })
    orders.value = res.items
    total.value = res.total
    statsStale.value = res.stats_stale
    statsFilter.setStatsStale(res.stats_stale)
    productOptions.value = ['全部商品', ...res.products]
  } finally {
    loading.value = false
  }
}

function shortName(name: string) {
  const plain = name.replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g, '')
  return plain.length > 6 ? `${plain.slice(0, 6)}…` : plain || name.slice(0, 6)
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

function confidenceLabel(c: OrderLine['confidence']) {
  const map = {
    high: '置信度高',
    medium: '置信度中',
    low: '置信度低',
    review: '待复核',
  }
  return map[c]
}

function toggleChat(id: string) {
  if (selectedChatIds.value.includes(id)) {
    selectedChatIds.value = selectedChatIds.value.filter((c) => c !== id)
  } else {
    selectedChatIds.value.push(id)
  }
  statsFilter.setChatIds([...selectedChatIds.value])
  loadOrders()
}

function removeChat(id: string) {
  selectedChatIds.value = selectedChatIds.value.filter((c) => c !== id)
  statsFilter.setChatIds([...selectedChatIds.value])
  loadOrders()
}

function onProductChange(e: { detail: { value: string | number } }) {
  const idx = Number(e.detail.value)
  const val = productOptions.value[idx] || '全部商品'
  product.value = val === '全部商品' ? '' : val
  statsFilter.setProduct(product.value)
  loadOrders()
}

function confirmDelete(item: OrderLine) {
  uni.showModal({
    title: '删除明细',
    content: `确定删除「${item.buyer_nickname}」的 ${item.product_name} ${item.quantity}${item.unit}？`,
    confirmColor: '#D81E1E',
    success: async (res) => {
      if (!res.confirm) return
      await deleteOrderLine(item.id)
      statsStale.value = true
      statsFilter.setStatsStale(true)
      uni.showToast({ title: '已删除', icon: 'success' })
      await loadOrders()
    },
  })
}

async function handleRegenerate() {
  regenerating.value = true
  try {
    await regenerateStats({
      chat_ids: selectedChatIds.value,
      from: from.value,
      to: to.value,
      product: product.value || undefined,
    })
    statsStale.value = false
    statsFilter.setStatsStale(false)
    uni.showToast({ title: '统计已更新', icon: 'success' })
  } finally {
    regenerating.value = false
  }
}

function openEdit(item: OrderLine) {
  uni.navigateTo({ url: `/pages/stats/order-edit?id=${item.id}` })
}

function openCreate() {
  uni.navigateTo({ url: '/pages/stats/order-edit?mode=create' })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 160rpx;
  box-sizing: border-box;
}

.stale-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
  padding: 20rpx 24rpx;
  margin-bottom: 16rpx;
  background: #fff0f0;
  border-radius: $radius-card;
  border: 1rpx solid rgba($color-danger, 0.2);
}

.stale-text {
  flex: 1;
  font-size: 26rpx;
  color: $color-danger;
}

.stale-btn {
  flex-shrink: 0;
  height: 56rpx;
  line-height: 56rpx;
  padding: 0 24rpx;
  margin: 0;
  font-size: 24rpx;
  color: #fff;
  background: $color-danger;
  border-radius: 999rpx;
  border: none;

  &::after {
    border: none;
  }
}

.filter-bar {
  padding: 24rpx;
  margin-bottom: 16rpx;
}

.chips-scroll {
  width: 100%;
  white-space: nowrap;
}

.chips {
  display: inline-flex;
  gap: 12rpx;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 6rpx;
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  border: 1rpx solid $color-border;
  font-size: 24rpx;
  color: $color-text;
  background: #fff;

  &.active {
    background: $color-primary;
    border-color: $color-primary;
    color: #fff;
  }
}

.chip-close {
  font-size: 26rpx;
  line-height: 1;
}

.filter-meta {
  margin-top: 20rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
}

.date-text {
  font-size: 24rpx;
  color: $color-text-secondary;
  flex: 1;
}

.product-picker {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 24rpx;
  color: $color-primary;
  padding: 8rpx 16rpx;
  background: $color-primary-light;
  border-radius: 999rpx;
}

.picker-arrow {
  font-size: 18rpx;
  opacity: 0.7;
}

.count-text {
  display: block;
  margin-top: 16rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.state-wrap {
  padding: 80rpx 48rpx;
  text-align: center;
}

.empty-text {
  display: block;
  font-size: 30rpx;
  color: $color-text;
  font-weight: 500;
}

.empty-hint {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.order-card {
  padding: 24rpx;
}

.order-head {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.order-time {
  font-size: 24rpx;
  color: $color-text-secondary;
  font-variant-numeric: tabular-nums;
}

.order-nick {
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;
}

.manual-tag {
  font-size: 20rpx;
  color: $color-primary;
  background: $color-primary-light;
  padding: 4rpx 12rpx;
  border-radius: 6rpx;
}

.order-body {
  margin-top: 16rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
}

.product-tag {
  display: flex;
  align-items: center;
  gap: 12rpx;
  padding: 10rpx 20rpx;
  border: 2rpx solid $color-primary;
  border-radius: 999rpx;
  font-size: 26rpx;
  color: $color-text;
  font-weight: 500;

  .qty {
    color: $color-primary;
  }
}

.confidence {
  flex-shrink: 0;
  font-size: 22rpx;
  padding: 6rpx 14rpx;
  border-radius: 6rpx;

  &.high {
    color: $color-primary;
    background: $color-primary-light;
  }
  &.medium {
    color: #c47a20;
    background: #fff6e8;
  }
  &.low {
    color: #b8860b;
    background: #fff9e6;
  }
  &.review {
    color: $color-danger;
    background: #fff0f0;
  }
}

.quote-block {
  margin-top: 16rpx;
  padding: 16rpx 20rpx;
  background: $color-bg;
  border-radius: 12rpx;
  border-left: 4rpx solid $color-border;
}

.quote {
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.6;
}

.order-actions {
  margin-top: 20rpx;
  padding-top: 16rpx;
  border-top: 1rpx solid $color-border;
  display: flex;
  justify-content: flex-end;
  gap: 32rpx;
}

.action-edit {
  font-size: 26rpx;
  color: $color-primary;
}

.action-delete {
  font-size: 26rpx;
  color: $color-danger;
}

.fab {
  position: fixed;
  right: 32rpx;
  bottom: calc(48rpx + env(safe-area-inset-bottom));
  width: 112rpx;
  height: 112rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, $color-primary 0%, $color-primary-dark 100%);
  box-shadow: 0 8rpx 24rpx rgba($color-primary, 0.45);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 100;

  &:active {
    transform: scale(0.96);
  }
}

.fab-icon {
  font-size: 40rpx;
  color: #fff;
  line-height: 1;
  font-weight: 300;
}

.fab-label {
  font-size: 20rpx;
  color: #fff;
  margin-top: 2rpx;
}
</style>
