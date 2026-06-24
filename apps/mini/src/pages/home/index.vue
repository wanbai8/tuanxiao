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
      <view class="metric" @tap="goMessages">
        <text class="metric-num">{{ summary.subscription_count }}</text>
        <text class="metric-label">订阅群</text>
      </view>
      <view class="metric-divider" />
      <view class="metric" @tap="goStats">
        <text class="metric-num" :class="{ danger: summary.pending_review > 0 }">
          {{ summary.pending_review }}
        </text>
        <text class="metric-label">待标记</text>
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
      <text class="section-title">我的群聊</text>
      <text class="section-link" @tap="goMessages">管理订阅 ›</text>
    </view>

    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="subscriptions.length" class="chat-list card">
      <view
        v-for="item in subscriptions"
        :key="item.id"
        class="chat-item"
        @tap="drillStats(item.chat_id)"
      >
        <view class="chat-accent" />
        <view class="chat-body">
          <view class="chat-row">
            <text class="chat-name">{{ item.name }}</text>
            <text class="chat-time">{{ formatShortDate(item.last_message_at) }}</text>
          </view>
          <text class="chat-preview">{{ item.last_message_preview }}</text>
        </view>
        <text class="chat-arrow">›</text>
      </view>
    </view>

    <view v-else class="empty card">
      <view class="empty-icon" />
      <text class="empty-title">尚未订阅群聊</text>
      <text class="empty-desc">添加订阅后即可自动采集接龙消息</text>
      <button class="empty-btn btn-primary" @tap="goMessages">去添加</button>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { fetchHomeSummary, fetchSubscriptions } from '@/api/subscription'
import { toastApiError } from '@/utils/api-helpers'
import { useStatsFilterStore } from '@/stores/stats-filter'
import { useUserStore } from '@/stores/user'
import type { Subscription } from '@/types/business'
import { formatShortDate, getDateHeader, getGreeting } from '@/utils/date'

const userStore = useUserStore()
const statsFilter = useStatsFilterStore()

const statusBarHeight = ref(20)
const loading = ref(true)
const subscriptions = ref<Subscription[]>([])
const summary = ref({ today_orders: 0, subscription_count: 0, pending_review: 0 })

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
    const [subs, sum] = await Promise.all([
      fetchSubscriptions(options?.sync),
      fetchHomeSummary(),
    ])
    subscriptions.value = subs
    summary.value = sum
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!options?.silent) loading.value = false
  }
}

function goStats() {
  uni.switchTab({ url: '/pages/stats/query' })
}

function goMessages() {
  uni.switchTab({ url: '/pages/subscription/list' })
}

function drillStats(chatId: string) {
  statsFilter.drillFromHome(chatId)
  uni.switchTab({ url: '/pages/stats/query' })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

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
  grid-template-columns: 1fr 1fr;
  gap: 20rpx;
  padding: 28rpx 20rpx;
}

.shortcut {
  padding: 20rpx 12rpx 16rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14rpx;
  background: #fff;
  border-radius: 12rpx;

  &:active {
    opacity: 0.85;
    transform: scale(0.98);
  }
}

.shortcut-icon {
  width: 112rpx;
  height: 112rpx;
}

.shortcut-label {
  font-size: 26rpx;
  color: $color-text;
  font-weight: 500;
}

.section-head {
  margin-top: 32rpx;
  margin-bottom: 16rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8rpx;
}

.loading-wrap {
  padding: 48rpx;
  text-align: center;
}

.chat-list {
  padding: 0;
  overflow: hidden;
}

.chat-item {
  display: flex;
  align-items: stretch;
  padding: 28rpx 24rpx 28rpx 0;
  border-bottom: 1rpx solid $color-border;

  &:last-child {
    border-bottom: none;
  }

  &:active {
    background: $color-primary-light;
  }
}

.chat-accent {
  width: 4rpx;
  margin-right: 20rpx;
  background: $color-primary;
  border-radius: 0 4rpx 4rpx 0;
  flex-shrink: 0;
}

.chat-body {
  flex: 1;
  min-width: 0;
}

.chat-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16rpx;
}

.chat-name {
  flex: 1;
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-time {
  font-size: 22rpx;
  color: $color-text-secondary;
  flex-shrink: 0;
}

.chat-preview {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-arrow {
  align-self: center;
  margin-left: 8rpx;
  font-size: 36rpx;
  color: #ccc;
  line-height: 1;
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
