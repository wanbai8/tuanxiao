<template>
  <view class="page">
    <view v-if="statsStale" class="stale-banner">
      <text class="stale-text">统计表已过期，删改后请重新生成</text>
      <button class="stale-btn" :loading="regenerating" @tap="handleRegenerate">重新生成</button>
    </view>

    <!-- 筛选 -->
    <view class="filter card">
      <scroll-view scroll-x class="chips-scroll" :show-scrollbar="false">
        <view class="chips">
          <view
            v-for="chip in chatChips"
            :key="chip.id"
            class="chip"
            :class="{ active: selectedChatIds.includes(chip.id) }"
            @tap="toggleChat(chip.id)"
          >
            <text class="chip-text">{{ chip.label }}</text>
            <text
              v-if="selectedChatIds.includes(chip.id)"
              class="chip-close"
              @tap.stop="removeChat(chip.id)"
            >×</text>
          </view>
        </view>
      </scroll-view>
      <view class="filter-row">
        <text class="date-text">{{ from }} 至 {{ to }}</text>
        <picker
          mode="selector"
          :range="productOptions"
          :value="productIndex"
          @change="onProductChange"
        >
          <view class="product-pill">
            <text>{{ productLabel }}</text>
            <text class="pill-arrow">▼</text>
          </view>
        </picker>
      </view>
    </view>

    <!-- 汇总条 -->
    <view v-if="!loading && orders.length" class="summary-strip">
      <view class="summary-item">
        <text class="summary-num">{{ total }}</text>
        <text class="summary-label">条明细</text>
      </view>
      <view class="summary-divider" />
      <view class="summary-item">
        <text class="summary-num">{{ buyerCount }}</text>
        <text class="summary-label">人下单</text>
      </view>
      <view v-if="product" class="summary-divider" />
      <view v-if="product" class="summary-product">
        <text class="summary-product-text">{{ product }}</text>
      </view>
    </view>

    <view v-if="loading" class="state-wrap">
      <text class="text-secondary">同步并加载明细…</text>
    </view>

    <view v-else-if="!orders.length" class="state-wrap card">
      <view class="empty-icon" />
      <text class="empty-text">暂无订单明细</text>
      <text class="empty-hint">调整筛选条件，或补录漏掉的订单</text>
      <button class="empty-btn btn-primary" @tap="openCreate">补录订单</button>
    </view>

    <!-- 表格式明细 -->
    <view v-else class="table-card card">
      <view class="table-head row">
        <text class="cell time">时间</text>
        <text class="cell buyer">团员</text>
        <text class="cell product">商品</text>
        <text class="cell qty">数量</text>
      </view>

      <view v-for="group in orderGroups" :key="group.label" class="group">
        <view class="group-label">
          <text>{{ group.label }}</text>
          <text class="group-count">{{ group.items.length }} 条</text>
        </view>

        <view
          v-for="item in group.items"
          :key="item.id"
          class="table-block"
        >
          <view
            class="table-row row"
            :class="{ expanded: expandedId === item.id }"
            @tap="toggleExpand(item.id)"
          >
            <text class="cell time">{{ formatTime(item.message_at) }}</text>
            <text class="cell buyer wrap">{{ item.buyer_nickname }}</text>
            <view class="cell product wrap">
              <view class="product-line">
                <view class="conf-dot" :class="item.confidence" />
                <text>{{ item.product_name }}</text>
                <text v-if="item.is_manual" class="manual-badge">补</text>
              </view>
            </view>
            <text class="cell qty">{{ formatQuantity(item.quantity, item.unit) }}</text>
          </view>

          <view v-if="expandedId === item.id" class="detail-panel">
            <view v-if="showChatName" class="detail-meta">
              <text class="meta-label">群聊</text>
              <text class="meta-value">{{ shortName(item.chat_name) }}</text>
            </view>
            <view class="detail-meta">
              <text class="meta-label">置信度</text>
              <text class="meta-value" :class="item.confidence">{{ confidenceLabel(item.confidence) }}</text>
            </view>
            <view v-if="item.raw_text" class="quote-box">
              <text class="quote">{{ item.raw_text }}</text>
            </view>
            <view class="detail-actions">
              <text class="action-btn edit" @tap.stop="openEdit(item)">编辑</text>
              <text class="action-btn delete" @tap.stop="confirmDelete(item)">删除</text>
            </view>
          </view>
        </view>
      </view>
    </view>

    <view class="footer safe-bottom">
      <button class="footer-btn outline" @tap="loadOrders">刷新</button>
      <button class="footer-btn primary" @tap="openCreate">补录订单</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onLoad, onShow } from '@dcloudio/uni-app'
import { fetchSubscriptions } from '@/api/subscription'
import {
  deleteOrderLine,
  fetchOrderLines,
  regenerateStats,
} from '@/api/stats'
import { useStatsFilterStore } from '@/stores/stats-filter'
import type { OrderLine } from '@/types/business'
import { pad2 } from '@/utils/date'
import { formatQuantity } from '@/utils/format-quantity'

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
const expandedId = ref('')

const productIndex = computed(() => {
  const idx = productOptions.value.indexOf(product.value || '全部商品')
  return idx >= 0 ? idx : 0
})

const productLabel = computed(() => product.value || '全部商品')

const buyerCount = computed(() => new Set(orders.value.map((o) => o.buyer_nickname)).size)

const showChatName = computed(() => selectedChatIds.value.length !== 1)

const orderGroups = computed(() => {
  const map = new Map<string, OrderLine[]>()
  for (const item of orders.value) {
    const label = dateGroupLabel(item.message_at)
    if (!map.has(label)) map.set(label, [])
    map.get(label)!.push(item)
  }
  return [...map.entries()].map(([label, items]) => ({ label, items }))
})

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

onPullDownRefresh(async () => {
  try {
    await loadOrders({ silent: true })
  } finally {
    uni.stopPullDownRefresh()
  }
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

async function loadOrders(options?: { silent?: boolean }) {
  if (!options?.silent) loading.value = true
  expandedId.value = ''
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
    if (!options?.silent) loading.value = false
  }
}

function shortName(name: string) {
  const plain = name.replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g, '')
  return plain.length > 8 ? `${plain.slice(0, 8)}…` : plain || name.slice(0, 8)
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

function dateGroupLabel(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '其他'
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const target = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  const diff = (today.getTime() - target.getTime()) / 86400000
  if (diff === 0) return '今天'
  if (diff === 1) return '昨天'
  return `${pad2(d.getMonth() + 1)}月${pad2(d.getDate())}日`
}

function confidenceLabel(c: OrderLine['confidence']) {
  const map = {
    high: '高',
    medium: '中',
    low: '低',
    review: '待复核',
  }
  return map[c]
}

function toggleExpand(id: string) {
  expandedId.value = expandedId.value === id ? '' : id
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
    content: `确定删除「${item.buyer_nickname}」的 ${item.product_name} ${formatQuantity(item.quantity, item.unit)}？`,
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
  padding-bottom: calc(160rpx + env(safe-area-inset-bottom));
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

.filter {
  padding: 24rpx 24rpx 20rpx;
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

.chip-text {
  max-width: 160rpx;
  overflow: hidden;
  text-overflow: ellipsis;
}

.chip-close {
  font-size: 26rpx;
  line-height: 1;
}

.filter-row {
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

.product-pill {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 24rpx;
  color: $color-primary;
  padding: 8rpx 18rpx;
  background: $color-primary-light;
  border-radius: 999rpx;
  max-width: 240rpx;

  text {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.pill-arrow {
  font-size: 18rpx;
  opacity: 0.7;
  flex-shrink: 0;
}

.summary-strip {
  display: flex;
  align-items: center;
  gap: 24rpx;
  padding: 20rpx 28rpx;
  margin-bottom: 16rpx;
  background: linear-gradient(135deg, $color-primary-light 0%, #fff 100%);
  border-radius: $radius-card;
  border: 1rpx solid rgba($color-primary, 0.15);
}

.summary-item {
  display: flex;
  align-items: baseline;
  gap: 8rpx;
}

.summary-num {
  font-size: 36rpx;
  font-weight: 700;
  color: $color-primary;
  font-variant-numeric: tabular-nums;
}

.summary-label {
  font-size: 24rpx;
  color: $color-text-secondary;
}

.summary-divider {
  width: 1rpx;
  height: 32rpx;
  background: rgba($color-primary, 0.2);
}

.summary-product {
  flex: 1;
  min-width: 0;
}

.summary-product-text {
  font-size: 26rpx;
  font-weight: 600;
  color: $color-text;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.state-wrap {
  padding: 80rpx 48rpx;
  text-align: center;
}

.empty-icon {
  width: 96rpx;
  height: 64rpx;
  border: 2rpx solid $color-border;
  border-radius: 8rpx;
  margin: 0 auto 24rpx;
  position: relative;

  &::before,
  &::after {
    content: '';
    position: absolute;
    left: 16rpx;
    right: 16rpx;
    height: 1rpx;
    background: $color-border;
  }

  &::before {
    top: 24rpx;
  }

  &::after {
    top: 40rpx;
  }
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

.empty-btn {
  margin-top: 32rpx;
  width: 280rpx;
  height: 72rpx;
  line-height: 72rpx;
  font-size: 28rpx;
}

.table-card {
  overflow: hidden;
  padding: 0;
}

.row {
  display: flex;
  align-items: flex-start;
}

.table-head {
  background: $color-page;
  font-weight: 600;
  font-size: 24rpx;
  color: $color-text;
  border-bottom: 1rpx solid $color-border;
}

.table-head .cell {
  padding: 16rpx 10rpx;
}

.table-row {
  font-size: 24rpx;
  color: $color-text;
  border-bottom: 1rpx solid $color-border;

  &.expanded {
    background: rgba($color-primary, 0.04);
  }

  &:active {
    background: $color-primary-light;
  }
}

.table-row .cell {
  padding: 18rpx 10rpx;
}

.cell {
  box-sizing: border-box;
  min-width: 0;

  &.wrap {
    white-space: normal;
    word-break: break-all;
    line-height: 1.45;
  }

  &.time {
    flex: 1.1;
    font-variant-numeric: tabular-nums;
    color: $color-text-secondary;
    font-size: 22rpx;
    white-space: nowrap;
  }

  &.buyer {
    flex: 0.9;
    font-weight: 600;
  }

  &.product {
    flex: 1.4;
  }

  &.qty {
    flex: 0.75;
    text-align: right;
    white-space: nowrap;
    color: $color-primary;
    font-weight: 600;
    padding-right: 16rpx;
  }
}

.group-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12rpx 20rpx;
  background: $color-bg;
  font-size: 22rpx;
  color: $color-text-secondary;
  border-bottom: 1rpx solid $color-border;
}

.group-count {
  font-variant-numeric: tabular-nums;
}

.product-line {
  display: flex;
  align-items: flex-start;
  gap: 8rpx;
}

.conf-dot {
  flex-shrink: 0;
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  margin-top: 10rpx;

  &.high {
    background: $color-primary;
  }

  &.medium {
    background: #c47a20;
  }

  &.low {
    background: #b8860b;
  }

  &.review {
    background: $color-danger;
  }
}

.manual-badge {
  flex-shrink: 0;
  font-size: 18rpx;
  color: $color-primary;
  background: $color-primary-light;
  padding: 2rpx 8rpx;
  border-radius: 4rpx;
  margin-left: 4rpx;
}

.detail-panel {
  padding: 16rpx 20rpx 20rpx;
  background: $color-page;
  border-bottom: 1rpx solid $color-border;
}

.detail-meta {
  display: flex;
  align-items: center;
  gap: 16rpx;
  margin-bottom: 10rpx;
  font-size: 24rpx;
}

.meta-label {
  color: $color-text-secondary;
  width: 96rpx;
  flex-shrink: 0;
}

.meta-value {
  color: $color-text;
  flex: 1;

  &.high {
    color: $color-primary;
  }

  &.medium {
    color: #c47a20;
  }

  &.low {
    color: #b8860b;
  }

  &.review {
    color: $color-danger;
  }
}

.quote-box {
  margin-top: 8rpx;
  padding: 16rpx 18rpx;
  background: #fff;
  border-radius: 12rpx;
  border-left: 4rpx solid rgba($color-primary, 0.35);
}

.quote {
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.65;
  word-break: break-all;
}

.detail-actions {
  display: flex;
  justify-content: flex-end;
  gap: 32rpx;
  margin-top: 16rpx;
  padding-top: 16rpx;
  border-top: 1rpx solid $color-border;
}

.action-btn {
  font-size: 26rpx;
  padding: 8rpx 0;

  &.edit {
    color: $color-primary;
  }

  &.delete {
    color: $color-danger;
  }
}

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  gap: 16rpx;
  padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  background: #fff;
  border-top: 1rpx solid $color-border;
  box-shadow: 0 -4rpx 24rpx rgba(0, 0, 0, 0.04);
}

.footer-btn {
  flex: 1;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
  border-radius: $radius-button;
  border: none;
  margin: 0;
  padding: 0;

  &::after {
    border: none;
  }

  &.outline {
    background: #fff;
    color: $color-primary;
    border: 2rpx solid $color-primary;
  }

  &.primary {
    background: $color-primary;
    color: #fff;
  }
}
</style>
