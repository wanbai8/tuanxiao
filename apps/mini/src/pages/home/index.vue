<template>
  <view class="page">
    <view class="hero" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="hero-inner">
        <text class="greeting">{{ greeting }}，{{ displayName }}</text>
        <text class="date-line">{{ dateHeader }}</text>
      </view>
    </view>

    <view class="metrics card">
      <view class="metric" @tap="goStats">
        <text class="metric-num">{{ summary.today_orders }}</text>
        <text class="metric-label">今日订单</text>
      </view>
      <view class="metric-divider" />
      <view class="metric" @tap="goStats">
        <text class="metric-num income">¥{{ formatIncome(summary.today_income) }}</text>
        <text class="metric-label">今日收入</text>
      </view>
      <view class="metric-divider" />
      <view class="metric" @tap="goPending">
        <text class="metric-num" :class="{ danger: summary.pending_review > 0 }">
          {{ summary.pending_review }}
        </text>
        <text class="metric-label">待确认</text>
        <view v-if="summary.pending_review > 0" class="metric-badge" />
      </view>
    </view>

    <view class="shortcuts card">
      <view
        v-for="item in shortcuts"
        :key="item.key"
        class="shortcut"
        @tap="item.action"
      >
        <image class="shortcut-icon" :src="item.icon" mode="aspectFit" />
        <text class="shortcut-label">{{ item.label }}</text>
      </view>
    </view>

    <view class="section-head">
      <text class="section-title">今日产品</text>
      <text class="section-link" @tap="goStats">统计查询 ›</text>
    </view>

    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="!hasSubs" class="empty card">
      <view class="empty-icon" />
      <text class="empty-title">尚未订阅群聊</text>
      <text class="empty-desc">添加订阅后即可自动汇总今日产品数据</text>
      <button class="empty-btn btn-primary" @tap="goMessages">去添加</button>
    </view>

    <template v-else>
      <view v-if="!stats.rows.length" class="empty card">
        <text class="empty-title">今日暂无订单</text>
        <text class="empty-desc">仅展示当日有接龙的产品；下拉可同步最新消息</text>
      </view>

      <view v-else class="table card">
        <view class="table-head row">
          <text class="cell product">商品名称</text>
          <text class="cell spec">规格</text>
          <text class="cell num">数量</text>
          <text class="cell num">人数</text>
        </view>
        <view
          v-for="(row, i) in stats.rows"
          :key="`${row.product}-${row.spec}-${row.unit}-${i}`"
          class="table-row row"
          @tap="goOrders(row.product)"
        >
          <view class="cell product product-cell">
            <image
              v-if="row.cover_image"
              class="product-thumb"
              :src="row.cover_image"
              mode="aspectFill"
            />
            <view v-else class="product-thumb product-thumb--ph">
              <text class="product-thumb-letter">{{ row.product.slice(0, 1) }}</text>
            </view>
            <text class="product-name">{{ row.product }}</text>
          </view>
          <text class="cell spec wrap">{{ row.spec || '—' }}</text>
          <text class="cell num qty">{{ formatQuantity(row.quantity, row.unit) }}</text>
          <text class="cell num">{{ row.buyer_count }}</text>
        </view>
      </view>

      <view v-if="stats.rows.length" class="footer-link" @tap="goOrders()">
        <text>查看今日明细 ›</text>
      </view>
    </template>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { fetchHomeSummary, fetchSubscriptions } from '@/api/subscription'
import { toastApiError } from '@/utils/api-helpers'
import { formatQuantity } from '@/utils/format-quantity'
import { useStatsFilterStore } from '@/stores/stats-filter'
import { useUserStore } from '@/stores/user'
import type { StatsSummary } from '@/types/business'
import { getDateHeader, getGreeting } from '@/utils/date'

const userStore = useUserStore()
const statsFilter = useStatsFilterStore()

const statusBarHeight = ref(20)
const loading = ref(true)
const chatIds = ref<string[]>([])
const summary = ref({ today_orders: 0, today_income: 0, pending_review: 0 })
const stats = ref<StatsSummary>({ rows: [], total_amount: 0, pending_review_count: 0 })

const hasSubs = computed(() => chatIds.value.length > 0)
const greeting = computed(() => getGreeting())
const dateHeader = computed(() => getDateHeader())
const displayName = computed(() => {
  const name = userStore.user?.nickname?.trim()
  return name || '团长'
})

const shortcuts = [
  {
    key: 'stats',
    label: '统计查询',
    icon: '/static/icons/shortcuts/stats.png',
    action: goStats,
  },
  {
    key: 'broadcast',
    label: '批量群发',
    icon: '/static/icons/shortcuts/broadcast.png',
    action: () => uni.navigateTo({ url: '/pages/broadcast/compose' }),
  },
  {
    key: 'subscribe',
    label: '群订阅',
    icon: '/static/icons/shortcuts/subscribe.png',
    action: () => uni.navigateTo({ url: '/pages/subscription/search' }),
  },
  {
    key: 'catalog',
    label: '产品管理',
    icon: '/static/icons/shortcuts/catalog.png',
    action: () => uni.navigateTo({ url: '/pages/catalog/list' }),
  },
  {
    key: 'export',
    label: '导出报表',
    icon: '/static/icons/shortcuts/export.png',
    action: () => uni.navigateTo({ url: '/pages/stats/export' }),
  },
]

onShow(() => {
  const sys = uni.getSystemInfoSync()
  statusBarHeight.value = sys.statusBarHeight || 20
  loadData()
})

onPullDownRefresh(async () => {
  try {
    await loadData({ sync: true, silent: true })
  } finally {
    uni.stopPullDownRefresh()
  }
})

async function loadData(options?: { sync?: boolean; silent?: boolean }) {
  if (!options?.silent) loading.value = true
  try {
    const subs = await fetchSubscriptions(options?.sync)
    chatIds.value = subs.map((s) => s.chat_id)
    const sum = await fetchHomeSummary(options?.sync === true)
    summary.value = sum
    stats.value = {
      rows: sum.product_rows ?? [],
      total_amount: 0,
      pending_review_count: sum.pending_review,
    }
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!options?.silent) loading.value = false
  }
}

function goStats() {
  uni.switchTab({ url: '/pages/stats/query' })
}

function goPending() {
  uni.navigateTo({ url: '/pages/stats/pending' })
}

function goMessages() {
  uni.switchTab({ url: '/pages/subscription/list' })
}

function goOrders(product?: string) {
  if (!stats.value.rows.length) return
  statsFilter.setPreset('today')
  statsFilter.setChatIds([...chatIds.value])
  if (product) statsFilter.setProduct(product)
  else statsFilter.clearProduct()
  const query = product ? `?product=${encodeURIComponent(product)}` : ''
  uni.navigateTo({ url: `/pages/stats/orders${query}` })
}

function formatIncome(n: number): string {
  const v = Number.isFinite(n) ? n : 0
  if (v <= 0) return '0'
  if (Number.isInteger(v)) return String(v)
  return v < 100 ? v.toFixed(1) : v.toFixed(0)
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 0 24rpx 24rpx;
  box-sizing: border-box;
}

.hero {
  margin: 0 -24rpx 0;
  background: linear-gradient(135deg, $color-primary 0%, $color-primary-dark 100%);
  padding-bottom: 72rpx;
}

.hero-inner {
  padding: 24rpx 32rpx 0;
}

.greeting {
  display: block;
  font-size: 40rpx;
  font-weight: 600;
  color: #fff;
}

.date-line {
  display: block;
  margin-top: 8rpx;
  font-size: 26rpx;
  color: rgba(255, 255, 255, 0.85);
}

.metrics {
  margin-top: -48rpx;
  display: flex;
  align-items: stretch;
  padding: 32rpx 0;
}

.metric {
  flex: 1;
  text-align: center;
  position: relative;
}

.metric-num {
  display: block;
  font-size: 48rpx;
  font-weight: 700;
  color: $color-text;
  line-height: 1.2;

  &.danger {
    color: $color-danger;
  }

  &.income {
    font-size: 40rpx;
    color: $color-danger;
  }
}

.metric-label {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.metric-badge {
  position: absolute;
  top: 0;
  right: 50%;
  margin-right: -48rpx;
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: $color-danger;
}

.metric-divider {
  width: 1rpx;
  background: $color-border;
  margin: 8rpx 0;
}

.shortcuts {
  margin-top: 24rpx;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16rpx;
  padding: 24rpx 16rpx;
}

.shortcut {
  padding: 16rpx 8rpx 12rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10rpx;
  background: #fff;
  border-radius: 12rpx;

  &:active {
    opacity: 0.85;
    transform: scale(0.98);
  }
}

.shortcut-icon {
  width: 88rpx;
  height: 88rpx;
}

.shortcut-label {
  font-size: 24rpx;
  color: $color-text;
  font-weight: 500;
  text-align: center;
}

.section-head {
  margin-top: 32rpx;
  margin-bottom: 16rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8rpx;
}

.section-title {
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.section-link {
  font-size: 24rpx;
  color: $color-primary;
}

.loading-wrap {
  padding: 48rpx;
  text-align: center;
}

.table {
  padding: 0;
  overflow: hidden;
}

.row {
  display: flex;
  align-items: center;
}

.table-head {
  background: $color-page;
  font-weight: 600;
  font-size: 24rpx;
  color: $color-text;
}

.table-row {
  font-size: 24rpx;
  color: $color-text;
  border-top: 1rpx solid $color-border;
  min-height: 80rpx;

  &:active {
    background: $color-primary-light;
  }
}

.table-head .cell {
  padding-top: 16rpx;
  padding-bottom: 16rpx;
}

.cell {
  flex: 1;
  padding: 20rpx 12rpx;
  min-width: 100rpx;
  box-sizing: border-box;

  &.product {
    flex: 1.8;
    min-width: 0;
  }

  &.spec {
    flex: 1.1;
    min-width: 0;
    font-size: 22rpx;
    color: $color-text-secondary;
  }

  &.product-cell {
    display: flex;
    align-items: center;
    gap: 12rpx;
    min-height: 80rpx;
  }

  &.num {
    flex: 0.9;
    text-align: right;
    display: flex;
    align-items: center;
    justify-content: flex-end;
  }

  &.qty {
    color: $color-danger;
    font-weight: 600;
    white-space: nowrap;
  }

  &.wrap {
    white-space: normal;
    word-break: break-all;
  }
}

.product-thumb {
  width: 48rpx;
  height: 48rpx;
  border-radius: 8rpx;
  flex-shrink: 0;
  background: $color-bg;
}

.product-thumb--ph {
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(145deg, $color-primary-light, #fff);
}

.product-thumb-letter {
  font-size: 22rpx;
  font-weight: 600;
  color: $color-primary;
}

.product-name {
  flex: 1;
  line-height: 1.4;
  word-break: break-all;
}

.footer-link {
  margin-top: 20rpx;
  text-align: center;
  font-size: 26rpx;
  color: $color-primary;
  padding: 16rpx;

  &:active {
    opacity: 0.7;
  }
}

.empty {
  padding: 64rpx 48rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.empty-icon {
  width: 96rpx;
  height: 96rpx;
  border: 3rpx dashed $color-border;
  border-radius: 24rpx;
  margin-bottom: 24rpx;
}

.empty-title {
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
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
