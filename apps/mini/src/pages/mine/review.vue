<template>
  <view class="page">
    <view class="tabs">
      <text
        v-for="tab in tabs"
        :key="tab.key"
        class="tab"
        :class="{ active: activeTab === tab.key }"
        @tap="switchTab(tab.key)"
      >{{ tab.label }}</text>
    </view>

    <view v-if="loading" class="state"><text class="text-secondary">加载中…</text></view>

    <view v-else-if="!users.length" class="empty card">
      <text>暂无{{ activeLabel }}用户</text>
    </view>

    <view v-else class="list">
      <view v-for="user in users" :key="user.id" class="user-card card">
        <image class="avatar" :src="avatarUrl(user)" mode="aspectFill" />
        <view class="user-body">
          <text class="nickname">{{ user.nickname }}</text>
          <text class="meta">{{ maskPhone(user.phone) }} · {{ formatApplied(user.applied_at) }}</text>
          <view v-if="user.status === 'pending'" class="actions">
            <button class="btn-approve" @tap="handleApprove(user.id, true)">通过</button>
            <button class="btn-reject" @tap="handleApprove(user.id, false)">拒绝</button>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { approveUser, fetchPendingUsers } from '@/api/users'
import type { PendingUser } from '@/types/business'

const tabs = [
  { key: 'pending' as const, label: '待审核' },
  { key: 'active' as const, label: '已通过' },
  { key: 'rejected' as const, label: '已拒绝' },
]

const activeTab = ref<PendingUser['status']>('pending')
const loading = ref(true)
const users = ref<PendingUser[]>([])

const activeLabel = computed(() => tabs.find((t) => t.key === activeTab.value)?.label || '')

onShow(() => loadUsers())

async function loadUsers() {
  loading.value = true
  try {
    users.value = await fetchPendingUsers(activeTab.value)
  } finally {
    loading.value = false
  }
}

function switchTab(key: PendingUser['status']) {
  activeTab.value = key
  loadUsers()
}

function maskPhone(phone: string) {
  if (phone.length < 7) return phone
  return `${phone.slice(0, 3)}****${phone.slice(-4)}`
}

function formatApplied(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => (n < 10 ? `0${n}` : `${n}`)
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} 申请`
}

function avatarUrl(user: PendingUser) {
  return (
    user.avatar_url ||
    'https://mmbiz.qpic.cn/mmbiz/icTdbqWNOwNRna42FI242Lcia07jQodd2FJGIYQfG0LAJGFxM4FbnQP6yfMxBgJ0F3YRqJCJ1aPAK2dQagdusBZg/0'
  )
}

async function handleApprove(id: string, approved: boolean) {
  await approveUser(id, approved)
  uni.showToast({ title: approved ? '已通过' : '已拒绝', icon: 'success' })
  await loadUsers()
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
}

.tabs {
  display: flex;
  gap: 32rpx;
  margin-bottom: 24rpx;
  padding: 0 8rpx;
  border-bottom: 1rpx solid $color-border;
}

.tab {
  padding-bottom: 16rpx;
  font-size: 28rpx;
  color: $color-text-secondary;
  position: relative;

  &.active {
    color: $color-primary;
    font-weight: 600;

    &::after {
      content: '';
      position: absolute;
      left: 0;
      right: 0;
      bottom: 0;
      height: 4rpx;
      background: $color-primary;
      border-radius: 2rpx;
    }
  }
}

.state,
.empty {
  padding: 80rpx;
  text-align: center;
  color: $color-text-secondary;
  font-size: 28rpx;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.user-card {
  display: flex;
  gap: 20rpx;
  padding: 28rpx;
}

.avatar {
  width: 88rpx;
  height: 88rpx;
  border-radius: 50%;
  flex-shrink: 0;
  background: $color-bg;
}

.nickname {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.meta {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.actions {
  display: flex;
  gap: 16rpx;
  margin-top: 20rpx;
}

.btn-approve,
.btn-reject {
  flex: 1;
  height: 64rpx;
  line-height: 64rpx;
  font-size: 26rpx;
  margin: 0;
  padding: 0;
  border-radius: $radius-button;

  &::after {
    border: none;
  }
}

.btn-approve {
  background: $color-primary;
  color: #fff;
}

.btn-reject {
  background: #fff;
  color: $color-danger;
  border: 2rpx solid $color-danger;
}
</style>
