<template>
  <view class="page">
    <view class="actions">
      <button class="btn-add btn-primary" @tap="goSearch">+ 添加订阅</button>
      <button class="btn-broadcast" @tap="goCompose">批量群发</button>
    </view>

    <view class="section-head">
      <text class="section-title">我的订阅 ({{ subscriptions.length }})</text>
    </view>

    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="subscriptions.length" class="sub-list">
      <view v-for="item in subscriptions" :key="item.id" class="sub-card card">
        <view class="sub-main" @tap="noop">
          <view class="sub-top">
            <text class="sub-name">{{ item.name }}</text>
            <view class="status-tag" :class="item.status">
              <view class="status-dot" />
              <text>{{ statusLabel(item.status) }}</text>
            </view>
          </view>
          <text class="sub-meta">最近消息 {{ formatDateTime(item.last_message_at) }}</text>
          <text class="sub-preview">{{ item.last_message_preview }}</text>
        </view>
        <view class="sub-cancel" @tap="confirmCancel(item)">
          <text>取消订阅</text>
        </view>
      </view>
    </view>

    <view v-else class="empty card">
      <text class="empty-title">还没有订阅群聊</text>
      <text class="empty-desc">添加订阅后，系统将自动采集群消息并解析接龙</text>
      <button class="empty-btn btn-primary" @tap="goSearch">添加第一个群聊</button>
    </view>

    <view v-if="broadcasts.length" class="broadcast-section">
      <view class="section-head">
        <text class="section-title">最近群发</text>
        <text class="section-link" @tap="goHistory">查看全部 ›</text>
      </view>
      <view class="broadcast-list card">
        <view
          v-for="item in broadcasts"
          :key="item.id"
          class="broadcast-item"
          @tap="goHistory"
        >
          <text class="broadcast-time">{{ formatShortBroadcast(item.sent_at) }}</text>
          <text class="broadcast-meta">{{ item.group_count }}个群 · {{ broadcastStatus(item.status) }}</text>
        </view>
      </view>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { fetchRecentBroadcasts } from '@/api/broadcast'
import { cancelSubscription, fetchSubscriptions } from '@/api/subscription'
import { toastApiError } from '@/utils/api-helpers'
import type { BroadcastRecord, Subscription } from '@/types/business'
import { formatDateTime } from '@/utils/date'

const loading = ref(true)
const subscriptions = ref<Subscription[]>([])
const broadcasts = ref<BroadcastRecord[]>([])

onShow(() => loadData())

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
    const [subs, bc] = await Promise.all([
      fetchSubscriptions(options?.sync),
      fetchRecentBroadcasts(3),
    ])
    subscriptions.value = subs
    broadcasts.value = bc
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!options?.silent) loading.value = false
  }
}

function statusLabel(status: Subscription['status']) {
  return status === 'collecting' ? '采集中' : '已开启'
}

function broadcastStatus(status: BroadcastRecord['status']) {
  if (status === 'success') return '全部成功'
  if (status === 'partial') return '部分成功'
  return '发送失败'
}

function formatShortBroadcast(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const m = d.getMonth() + 1
  const day = d.getDate()
  const h = d.getHours()
  const min = d.getMinutes()
  return `${m < 10 ? '0' + m : m}-${day < 10 ? '0' + day : day} ${h < 10 ? '0' + h : h}:${min < 10 ? '0' + min : min}`
}

function confirmCancel(item: Subscription) {
  uni.showModal({
    title: '取消订阅',
    content: `确定取消订阅「${item.name}」？`,
    confirmColor: '#D81E1E',
    success: async (res) => {
      if (!res.confirm) return
      await cancelSubscription(item.id)
      uni.showToast({ title: '已取消订阅', icon: 'success' })
      await loadData()
    },
  })
}

function goSearch() {
  uni.navigateTo({ url: '/pages/subscription/search' })
}

function goCompose() {
  uni.navigateTo({ url: '/pages/broadcast/compose' })
}

function goHistory() {
  uni.navigateTo({ url: '/pages/broadcast/history' })
}

function noop() {}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  box-sizing: border-box;
}

.actions {
  display: flex;
  gap: 16rpx;
}

.btn-add {
  flex: 1;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 28rpx;
  margin: 0;
  padding: 0;
}

.btn-broadcast {
  flex: 1;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 28rpx;
  margin: 0;
  padding: 0;
  background: #fff;
  color: $color-danger;
  border: 2rpx solid $color-danger;
  border-radius: $radius-button;

  &::after {
    border: none;
  }
}

.section-head {
  margin: 32rpx 0 16rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8rpx;
}

.loading-wrap {
  padding: 48rpx;
  text-align: center;
}

.sub-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.sub-card {
  padding: 0;
  overflow: hidden;
}

.sub-main {
  padding: 28rpx;
}

.sub-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16rpx;
}

.sub-name {
  flex: 1;
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;
  line-height: 1.4;
}

.status-tag {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 22rpx;
  padding: 6rpx 12rpx;
  border-radius: 999rpx;
  flex-shrink: 0;

  &.active {
    background: rgba($color-primary, 0.12);
    color: $color-primary;
    .status-dot { background: $color-primary; }
  }

  &.collecting {
    background: rgba($color-wechat, 0.12);
    color: $color-wechat;
    .status-dot { background: $color-wechat; }
  }
}

.status-dot {
  width: 10rpx;
  height: 10rpx;
  border-radius: 50%;
}

.sub-meta {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.sub-preview {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sub-cancel {
  border-top: 1rpx solid $color-border;
  padding: 20rpx;
  text-align: center;
  font-size: 26rpx;
  color: $color-danger;

  &:active {
    background: #fff0f0;
  }
}

.empty {
  margin-top: 16rpx;
  padding: 64rpx 48rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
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
  line-height: 1.6;
}

.empty-btn {
  margin-top: 32rpx;
  width: 320rpx;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
}

.broadcast-section {
  margin-top: 16rpx;
}

.broadcast-list {
  padding: 0;
  overflow: hidden;
}

.broadcast-item {
  padding: 28rpx;
  border-bottom: 1rpx solid $color-border;
  display: flex;
  justify-content: space-between;
  align-items: center;

  &:last-child {
    border-bottom: none;
  }

  &:active {
    background: $color-primary-light;
  }
}

.broadcast-time {
  font-size: 28rpx;
  color: $color-text;
}

.broadcast-meta {
  font-size: 24rpx;
  color: $color-text-secondary;
}
</style>
