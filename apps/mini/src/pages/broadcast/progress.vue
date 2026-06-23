<template>
  <view class="page">
    <view class="progress-card card">
      <view class="progress-bar">
        <view class="progress-fill" :style="{ width: percent + '%' }" />
      </view>
      <text class="progress-title">{{ statusTitle }}</text>
      <text class="progress-sub">{{ statusSub }}</text>
    </view>

    <view class="list card">
      <view v-for="item in job?.items || []" :key="item.chat_id" class="row">
        <text class="name">{{ item.chat_name }}</text>
        <view class="status-wrap">
          <text v-if="item.status === 'success'" class="ok">✓ 成功</text>
          <text v-else-if="item.status === 'failed'" class="fail">✗ 失败</text>
          <text v-else-if="item.status === 'sending'" class="sending">发送中…</text>
          <text v-else class="pending">等待中</text>
        </view>
      </view>
      <view v-for="item in failedItems" :key="'err-' + item.chat_id" class="error-row">
        <text class="error-text">{{ item.error || '发送失败' }}</text>
      </view>
    </view>

    <view class="footer safe-bottom">
      <button class="btn-primary done-btn" :disabled="!isDone" @tap="handleDone">完成</button>
      <button v-if="hasFailed" class="retry-btn" :loading="retrying" @tap="handleRetry">
        重试失败项
      </button>
      <text class="history-link" @tap="goHistory">查看历史记录</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onUnload } from '@dcloudio/uni-app'
import { fetchBroadcastJob, retryFailedBroadcast } from '@/api/broadcast'
import type { BroadcastJob } from '@/types/business'

const jobId = ref('')
const job = ref<BroadcastJob | null>(null)
const retrying = ref(false)
let pollTimer: ReturnType<typeof setInterval> | null = null

const percent = computed(() => {
  if (!job.value?.total) return 0
  return Math.round((job.value.progress / job.value.total) * 100)
})

const isDone = computed(() => job.value?.status === 'completed')
const hasFailed = computed(() => job.value?.items.some((i) => i.status === 'failed'))
const failedItems = computed(() => job.value?.items.filter((i) => i.status === 'failed') || [])

const statusTitle = computed(() => {
  if (!job.value) return '加载中…'
  if (job.value.status === 'completed') return '发送完成'
  return `正在发送 ${job.value.progress}/${job.value.total}`
})

const statusSub = computed(() => {
  if (!job.value || job.value.status === 'running') return '正在发送中…'
  if (hasFailed.value) return '部分群发送失败'
  return '全部发送成功'
})

onLoad((query) => {
  jobId.value = String(query?.jobId || '')
  startPoll()
})

onUnload(() => {
  if (pollTimer) clearInterval(pollTimer)
})

function startPoll() {
  poll()
  pollTimer = setInterval(poll, 1200)
}

async function poll() {
  if (!jobId.value) return
  const data = await fetchBroadcastJob(jobId.value)
  if (data) {
    job.value = data
    if (data.status === 'completed' && pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }
}

function handleDone() {
  uni.navigateBack()
}

async function handleRetry() {
  retrying.value = true
  try {
    const data = await retryFailedBroadcast(jobId.value)
    if (data) {
      job.value = data
      if (data.status !== 'completed') startPoll()
    }
  } finally {
    retrying.value = false
  }
}

function goHistory() {
  uni.navigateTo({ url: '/pages/broadcast/history' })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 280rpx;
}

.progress-card {
  padding: 40rpx 32rpx;
  text-align: center;
  margin-bottom: 16rpx;
}

.progress-bar {
  height: 12rpx;
  background: $color-border;
  border-radius: 6rpx;
  overflow: hidden;
  margin-bottom: 28rpx;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, $color-primary, $color-primary-dark);
  border-radius: 6rpx;
  transition: width 0.3s;
}

.progress-title {
  display: block;
  font-size: 36rpx;
  font-weight: 700;
  color: $color-text;
}

.progress-sub {
  display: block;
  margin-top: 8rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
}

.list {
  padding: 0;
  overflow: hidden;
}

.row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 28rpx;
  border-bottom: 1rpx solid $color-border;
  gap: 16rpx;
}

.name {
  flex: 1;
  font-size: 28rpx;
  color: $color-text;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ok {
  color: $color-wechat;
  font-size: 26rpx;
}
.fail {
  color: $color-danger;
  font-size: 26rpx;
}
.sending {
  color: $color-primary;
  font-size: 26rpx;
}
.pending {
  color: $color-text-secondary;
  font-size: 26rpx;
}

.error-row {
  padding: 0 28rpx 16rpx;
}

.error-text {
  font-size: 22rpx;
  color: $color-text-secondary;
}

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  background: #fff;
  padding: 20rpx 24rpx;
  padding-bottom: calc(20rpx + env(safe-area-inset-bottom));
  border-top: 1rpx solid $color-border;
}

.done-btn {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
}

.retry-btn {
  width: 100%;
  height: 80rpx;
  line-height: 80rpx;
  margin-top: 16rpx;
  background: #fff;
  color: $color-danger;
  border: 2rpx solid $color-danger;
  border-radius: $radius-button;
  font-size: 28rpx;

  &::after {
    border: none;
  }
}

.history-link {
  display: block;
  text-align: center;
  margin-top: 16rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
}
</style>
