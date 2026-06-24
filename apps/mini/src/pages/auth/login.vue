<template>
  <view class="login-page">
    <view class="status-bar" :style="{ height: statusBarHeight + 'px' }" />

    <view class="brand">
      <view class="logo" aria-label="团效助手">
        <view class="logo-ring" />
        <view class="logo-chart">
          <view class="bar b1" />
          <view class="bar b2" />
          <view class="bar b3" />
        </view>
      </view>
      <text class="title">团效助手</text>
      <text class="subtitle">微信群接龙统计与群发</text>
    </view>

    <view class="panel">
      <button
        class="wx-btn"
        :loading="loading"
        :disabled="loading"
        @tap="handleWxLogin"
      >
        <view class="wx-btn-inner">
          <image
            class="wx-icon"
            src="/static/icons/wechat-icon-white.png"
            mode="aspectFit"
          />
          <text>微信一键登录</text>
        </view>
      </button>

      <view class="agreement" @tap="toggleAgree">
        <view class="checkbox" :class="{ checked: agreed }">
          <text v-if="agreed" class="check-mark">✓</text>
        </view>
        <text class="agreement-text">
          已阅读并同意
          <text class="link" @tap.stop="openDoc('agreement')">《用户协议》</text>
          与
          <text class="link" @tap.stop="openDoc('privacy')">《隐私政策》</text>
        </text>
      </view>
    </view>

    <text class="footer-note">登录即表示同意相关服务条款</text>

    <view v-if="showAgreementModal" class="modal-mask" @tap="closeAgreementModal">
      <view class="modal-card" @tap.stop>
        <text class="modal-title">用户协议与隐私政策</text>
        <text class="modal-desc">
          请阅读并同意
          <text class="link" @tap.stop="openDoc('agreement')">《用户协议》</text>
          与
          <text class="link" @tap.stop="openDoc('privacy')">《隐私政策》</text>
          后继续使用团效助手
        </text>
        <view class="modal-actions">
          <button class="modal-btn cancel" @tap="closeAgreementModal">取消</button>
          <button class="modal-btn agree" :loading="loading" @tap="agreeAndLogin">同意</button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { ApiError } from '@/api/http'
import { getWxLoginCode } from '@/api/auth'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const loading = ref(false)
const agreed = ref(false)
const showAgreementModal = ref(false)
const statusBarHeight = ref(20)

onLoad(async () => {
  const sys = uni.getSystemInfoSync()
  statusBarHeight.value = sys.statusBarHeight || 20

  if (userStore.isLoggedIn && userStore.user) {
    userStore.routeAfterLogin(userStore.user)
    return
  }
  if (userStore.isRegistered) {
    loading.value = true
    const user = await userStore.silentLogin()
    loading.value = false
    if (user) {
      userStore.routeAfterLogin(user)
    }
  }
})

function toggleAgree() {
  agreed.value = !agreed.value
}

function openDoc(type: 'agreement' | 'privacy') {
  uni.showToast({
    title: type === 'agreement' ? '用户协议待完善' : '隐私政策待完善',
    icon: 'none',
  })
}

async function handleWxLogin() {
  if (loading.value) return
  if (!agreed.value) {
    showAgreementModal.value = true
    return
  }
  await doWxLogin()
}

function closeAgreementModal() {
  if (loading.value) return
  showAgreementModal.value = false
}

async function agreeAndLogin() {
  agreed.value = true
  showAgreementModal.value = false
  await doWxLogin()
}

async function doWxLogin() {
  if (loading.value) return
  loading.value = true
  try {
    const code = await getWxLoginCode()
    const user = await userStore.loginWithCode(code)
    userStore.routeAfterLogin(user)
  } catch (e) {
    const msg = e instanceof ApiError ? e.message : '登录失败，请重试'
    uni.showToast({ title: msg, icon: 'none', duration: 2500 })
  } finally {
    loading.value = false
  }
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.login-page {
  min-height: 100vh;
  background: $color-page;
  display: flex;
  flex-direction: column;
  padding: 0 48rpx  calc(48rpx + env(safe-area-inset-bottom));
  box-sizing: border-box;
}

.status-bar {
  width: 100%;
  flex-shrink: 0;
}

.brand {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding-top: 40rpx;
  padding-bottom: 80rpx;
}

.logo {
  position: relative;
  width: 160rpx;
  height: 160rpx;
  margin-bottom: 40rpx;
}

.logo-ring {
  position: absolute;
  inset: 0;
  border: 4rpx solid rgba($color-primary, 0.35);
  border-radius: 40rpx;
  transform: rotate(8deg);
}

.logo-chart {
  position: absolute;
  inset: 24rpx;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 12rpx;
}

.bar {
  width: 16rpx;
  border-radius: 8rpx 8rpx 4rpx 4rpx;
  background: linear-gradient(180deg, $color-primary 0%, $color-primary-dark 100%);
}

.b1 { height: 36rpx; opacity: 0.55; }
.b2 { height: 56rpx; }
.b3 { height: 44rpx; opacity: 0.75; }

.title {
  font-size: 48rpx;
  font-weight: 700;
  color: $color-text;
  letter-spacing: 2rpx;
}

.subtitle {
  margin-top: 16rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
}

.panel {
  flex-shrink: 0;
}

.wx-btn {
  width: 100%;
  height: 96rpx;
  line-height: 96rpx;
  background: $color-wechat;
  border-radius: $radius-button;
  border: none;
  padding: 0;
  margin: 0;

  &::after {
    border: none;
  }
}

.wx-btn[disabled] {
  opacity: 0.65;
}

.wx-btn-inner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16rpx;
  color: #fff;
  font-size: 32rpx;
  font-weight: 500;
}

.wx-icon {
  width: 40rpx;
  height: 40rpx;
  flex-shrink: 0;
}

.agreement {
  display: flex;
  align-items: flex-start;
  gap: 16rpx;
  margin-top: 32rpx;
  padding: 0 8rpx;
}

.checkbox {
  width: 32rpx;
  height: 32rpx;
  border: 2rpx solid $color-border;
  border-radius: 8rpx;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-top: 4rpx;
  background: #fff;
}

.checkbox.checked {
  background: $color-primary;
  border-color: $color-primary;
}

.check-mark {
  color: #fff;
  font-size: 22rpx;
  line-height: 1;
}

.agreement-text {
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.6;
}

.link {
  color: $color-primary;
}

.footer-note {
  margin-top: 48rpx;
  text-align: center;
  font-size: 22rpx;
  color: $color-text-secondary;
  flex-shrink: 0;
}

.modal-mask {
  position: fixed;
  inset: 0;
  z-index: 1000;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48rpx;
  box-sizing: border-box;
}

.modal-card {
  width: 100%;
  max-width: 600rpx;
  background: #fff;
  border-radius: $radius-card;
  padding: 48rpx 40rpx 32rpx;
  box-sizing: border-box;
}

.modal-title {
  display: block;
  font-size: 34rpx;
  font-weight: 600;
  color: $color-text;
  text-align: center;
}

.modal-desc {
  display: block;
  margin-top: 24rpx;
  font-size: 28rpx;
  color: $color-text-secondary;
  line-height: 1.7;
  text-align: center;
}

.modal-actions {
  display: flex;
  gap: 24rpx;
  margin-top: 40rpx;
}

.modal-btn {
  flex: 1;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
  border-radius: $radius-button;
  border: none;
  padding: 0;
  margin: 0;

  &::after {
    border: none;
  }

  &.cancel {
    background: $color-bg;
    color: $color-text;
  }

  &.agree {
    background: $color-primary;
    color: #fff;
  }
}
</style>
