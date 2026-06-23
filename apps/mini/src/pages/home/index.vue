<template>
  <view class="page">
    <view class="header">
      <text class="greeting">工作台</text>
      <text class="hint">登录成功，首页待完善</text>
    </view>
  </view>
</template>

<script setup lang="ts"></script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
}

.header {
  padding: 48rpx;
  background: linear-gradient(135deg, $color-primary 0%, $color-primary-dark 100%);
  color: #fff;
}

.greeting {
  font-size: 40rpx;
  font-weight: 600;
}

.hint {
  display: block;
  margin-top: 12rpx;
  font-size: 26rpx;
  opacity: 0.9;
}
</style>
