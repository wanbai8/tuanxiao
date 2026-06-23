<template>
  <view class="page">
    <view class="card">
      <text class="title">账号审核中</text>
      <text class="desc">审核通过后可订阅群聊、查看统计与导出报表</text>
      <button class="btn" @tap="goLogin">返回登录</button>
    </view>
  </view>
</template>

<script setup lang="ts">
function goLogin() {
  uni.redirectTo({ url: '/pages/auth/login' })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 48rpx;
  display: flex;
  align-items: center;
}

.card {
  width: 100%;
  background: $color-primary-light;
  border-radius: $radius-card;
  padding: 48rpx;
}

.title {
  display: block;
  font-size: 36rpx;
  font-weight: 600;
  color: $color-text;
}

.desc {
  display: block;
  margin-top: 16rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
  line-height: 1.6;
}

.btn {
  margin-top: 40rpx;
  background: $color-primary;
  color: #fff;
  border-radius: $radius-button;
  font-size: 28rpx;
  &::after { border: none; }
}
</style>
