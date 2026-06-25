<template>
  <view class="page">
    <view class="profile">
      <view class="profile-bg" />
      <view class="profile-body">
        <image
          class="avatar"
          :src="avatarUrl"
          mode="aspectFill"
        />
        <view class="profile-info">
          <view class="name-row">
            <text class="nickname">{{ displayName }}</text>
            <view class="role-tag">{{ roleLabel }}</view>
          </view>
          <view class="status-row">
            <view class="status-dot" :class="statusClass" />
            <text class="status-text">{{ statusText }}</text>
          </view>
        </view>
      </view>
    </view>

    <view class="menu card">
      <view class="menu-item">
        <text class="menu-label">服务状态</text>
        <view class="menu-value">
          <view class="health-dot" :class="healthOk ? 'ok' : 'fail'" />
          <text>{{ healthOk ? '连接正常' : '连接失败' }}</text>
        </view>
      </view>
      <view class="menu-item tap" @tap="goCatalog">
        <text class="menu-label">产品管理</text>
        <text class="menu-arrow">›</text>
      </view>
      <view class="menu-item tap" @tap="goAgent">
        <view class="menu-left">
          <text class="menu-label">AI 助手</text>
          <text class="menu-desc">智能问答 · Cursor Agent</text>
        </view>
        <text class="menu-arrow">›</text>
      </view>
      <view class="menu-item tap" @tap="goGuide">
        <text class="menu-label">使用说明</text>
        <text class="menu-arrow">›</text>
      </view>
      <view class="menu-item tap" @tap="showAbout">
        <text class="menu-label">关于团效助手</text>
        <text class="menu-arrow">›</text>
      </view>
    </view>

    <view class="logout-wrap">
      <text class="logout" @tap="handleLogout">退出登录</text>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { fetchMe } from '@/api/auth'
import { API_BASE_URL } from '@/config'
import { useUserStore } from '@/stores/user'
import { goLogin } from '@/utils/auth-guard'

const userStore = useUserStore()
const healthOk = ref(true)

const displayName = computed(() => userStore.user?.nickname?.trim() || '团长')
const avatarUrl = computed(
  () =>
    userStore.user?.avatar_url ||
    'https://mmbiz.qpic.cn/mmbiz/icTdbqWNOwNRna42FI242Lcia07jQodd2FJGIYQfG0LAJGFxM4FbnQP6yfMxBgJ0F3YRqJCJ1aPAK2dQagdusBZg/0',
)
const roleLabel = computed(() => {
  const role = userStore.user?.role
  if (role === 'partner') return '合伙人'
  return '团长'
})
const statusClass = computed(() => {
  if (userStore.isTrialExpired) return 'fail'
  if (userStore.user?.status === 'active') return 'ok'
  return 'pending'
})
const statusText = computed(() => {
  const user = userStore.user
  if (!user) return ''
  if (user.status !== 'active') return '账号不可用'
  if (user.trial_active === false) return '试用已结束'
  if (user.trial_days_remaining == null) return '已开通'
  if (user.trial_days_remaining === 0) return '试用今日到期'
  return `免费试用剩余 ${user.trial_days_remaining} 天`
})

onShow(() => {
  checkHealth()
  refreshProfile()
})

async function refreshProfile() {
  if (!userStore.token) return
  try {
    const user = await fetchMe()
    userStore.persist(userStore.token, user)
  } catch {
    /* ignore */
  }
}

function checkHealth() {
  uni.request({
    url: `${API_BASE_URL}/health`,
    timeout: 3000,
    success: (res) => {
      healthOk.value = res.statusCode >= 200 && res.statusCode < 300
    },
    fail: () => {
      healthOk.value = false
    },
  })
}

function showAbout() {
  uni.showModal({
    title: '关于团效助手',
    content: '微信群接龙统计与群发工具\n版本 1.0.0',
    showCancel: false,
  })
}

function goCatalog() {
  uni.navigateTo({ url: '/pages/catalog/list' })
}

function goAgent() {
  uni.navigateTo({ url: '/pages/agent/chat' })
}

function goGuide() {
  uni.navigateTo({ url: '/pages/mine/guide' })
}

function handleLogout() {
  uni.showModal({
    title: '退出登录',
    content: '确定退出当前账号？',
    success: (res) => {
      if (!res.confirm) return
      userStore.clear()
      goLogin()
    },
  })
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
}

.profile {
  position: relative;
  padding: 48rpx 32rpx 40rpx;
  overflow: hidden;
}

.profile-bg {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, $color-primary-light 0%, $color-bg 100%);
}

.profile-body {
  position: relative;
  display: flex;
  align-items: center;
  gap: 24rpx;
}

.avatar {
  width: 120rpx;
  height: 120rpx;
  border-radius: 50%;
  background: #fff;
  border: 4rpx solid #fff;
  flex-shrink: 0;
}

.profile-info {
  flex: 1;
  min-width: 0;
}

.name-row {
  display: flex;
  align-items: center;
  gap: 16rpx;
  flex-wrap: wrap;
}

.nickname {
  font-size: 36rpx;
  font-weight: 700;
  color: $color-text;
}

.role-tag {
  font-size: 22rpx;
  color: #fff;
  background: $color-primary;
  padding: 6rpx 16rpx;
  border-radius: 999rpx;
}

.status-row {
  display: flex;
  align-items: center;
  gap: 10rpx;
  margin-top: 12rpx;
}

.status-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;

  &.ok { background: $color-wechat; }
  &.pending { background: $color-primary; }
  &.fail { background: $color-danger; }
}

.status-text {
  font-size: 26rpx;
  color: $color-text-secondary;
}

.menu {
  margin: 0 24rpx;
  padding: 0;
  overflow: hidden;
}

.menu-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 32rpx 28rpx;
  border-bottom: 1rpx solid $color-border;

  &:last-child {
    border-bottom: none;
  }

  &.tap:active {
    background: $color-primary-light;
  }
}

.menu-label {
  font-size: 28rpx;
  color: $color-text;
}

.menu-left {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}

.menu-desc {
  font-size: 22rpx;
  color: $color-text-secondary;
}

.menu-value {
  display: flex;
  align-items: center;
  gap: 10rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
}

.health-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;

  &.ok { background: $color-wechat; }
  &.fail { background: $color-danger; }
}

.menu-right {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.menu-arrow {
  font-size: 36rpx;
  color: #ccc;
  line-height: 1;
}

.badge {
  min-width: 32rpx;
  height: 32rpx;
  line-height: 32rpx;
  padding: 0 10rpx;
  border-radius: 999rpx;
  background: $color-danger;
  color: #fff;
  font-size: 20rpx;
  text-align: center;
}

.logout-wrap {
  margin-top: 64rpx;
  text-align: center;
}

.logout {
  font-size: 28rpx;
  color: $color-text-secondary;
  padding: 24rpx 48rpx;

  &:active {
    color: $color-text;
  }
}
</style>
