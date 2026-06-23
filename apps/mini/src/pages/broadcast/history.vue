<template>
  <view class="page">
    <view v-if="loading" class="state"><text class="text-secondary">加载中…</text></view>

    <view v-else-if="!records.length" class="empty card">
      <view class="empty-icon" />
      <text>暂无群发记录</text>
    </view>

    <view v-else class="list">
      <view
        v-for="item in records"
        :key="item.id"
        class="record card"
        @tap="openDetail(item.id)"
      >
        <text class="time">{{ formatTime(item.sent_at) }}</text>
        <view class="main-row">
          <text class="main-text">
            {{ item.type === 'image' ? '图片' : '文字' }} · {{ item.group_count }}个群
          </text>
          <text class="status-tag" :class="item.status">{{ statusLabel(item.status) }}</text>
        </view>
        <text class="preview">预览：{{ item.preview || '—' }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { fetchBroadcastHistory } from '@/api/broadcast'
import type { BroadcastRecord } from '@/types/business'

const loading = ref(true)
const records = ref<BroadcastRecord[]>([])

onShow(() => loadData())

async function loadData() {
  loading.value = true
  try {
    records.value = await fetchBroadcastHistory()
  } finally {
    loading.value = false
  }
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => (n < 10 ? `0${n}` : `${n}`)
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function statusLabel(s: BroadcastRecord['status']) {
  if (s === 'success') return '全部成功'
  if (s === 'partial') return '部分失败'
  return '发送失败'
}

function openDetail(id: string) {
  uni.navigateTo({ url: `/pages/broadcast/progress?jobId=${id}&readonly=1` })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
}

.state {
  padding: 80rpx;
  text-align: center;
}

.empty {
  padding: 80rpx;
  text-align: center;
  color: $color-text-secondary;
  font-size: 28rpx;
}

.empty-icon {
  width: 96rpx;
  height: 96rpx;
  margin: 0 auto 24rpx;
  border: 3rpx dashed $color-border;
  border-radius: 50%;
  transform: rotate(-30deg);
}

.list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.record {
  padding: 28rpx;
}

.time {
  font-size: 24rpx;
  color: $color-text-secondary;
}

.main-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12rpx;
  gap: 16rpx;
}

.main-text {
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;
}

.status-tag {
  font-size: 22rpx;
  padding: 4rpx 12rpx;
  border-radius: 6rpx;

  &.success {
    color: $color-wechat;
    background: rgba($color-wechat, 0.12);
  }
  &.partial,
  &.failed {
    color: $color-danger;
    background: #fff0f0;
  }
}

.preview {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
