<template>
  <view class="page">
    <view v-if="rejected" class="reject-banner">
      <text>账号已停用，请联系管理员</text>
    </view>

    <view class="status-card card">
      <view class="status-icon">{{ trialExpired ? '⏰' : '⏳' }}</view>
      <text class="status-title">{{ statusTitle }}</text>
      <text class="status-desc">{{ statusDesc }}</text>
    </view>

    <view v-if="!trialExpired" class="form card">
      <text class="field-label">手机号（选填）</text>
      <input
        v-model="phone"
        class="field-input"
        type="number"
        maxlength="11"
        placeholder="方便我们联系您续费或开通"
      />
      <button class="submit-btn btn-primary" :loading="submitting" @tap="handleSubmit">
        保存联系方式
      </button>
    </view>

    <text class="contact-link" @tap="contactAdmin">联系管理员开通</text>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { fetchMe } from '@/api/auth'
import { request } from '@/api/http'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const phone = ref('')
const submitting = ref(false)

const rejected = computed(() => userStore.user?.status === 'rejected')
const trialExpired = computed(() => userStore.isTrialExpired)

const statusTitle = computed(() => {
  if (rejected.value) return '账号不可用'
  if (trialExpired.value) return '免费试用已结束'
  return '账号不可用'
})

const statusDesc = computed(() => {
  if (rejected.value) return '如有疑问请联系管理员'
  if (trialExpired.value) return '7 天免费试用已到期，续费后可继续使用订阅、统计与群发功能'
  return '请重新登录或联系管理员'
})

onShow(async () => {
  phone.value = userStore.user?.phone || ''
  try {
    const user = await fetchMe()
    userStore.persist(userStore.token, user)
    if (userStore.canUseApp) {
      uni.switchTab({ url: '/pages/home/index' })
    }
  } catch {
    /* ignore */
  }
})

async function handleSubmit() {
  submitting.value = true
  try {
    await request('/api/v1/users/me', {
      method: 'PATCH',
      auth: true,
      data: { phone: phone.value },
    })
    uni.showToast({ title: '已保存', icon: 'success' })
  } catch {
    uni.showToast({ title: '保存失败', icon: 'none' })
  } finally {
    submitting.value = false
  }
}

function contactAdmin() {
  uni.showToast({ title: '请联系系统管理员续费', icon: 'none' })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx 32rpx;
}

.reject-banner {
  padding: 20rpx 24rpx;
  margin-bottom: 16rpx;
  background: #fff0f0;
  border-radius: $radius-card;
  font-size: 26rpx;
  color: $color-danger;
  text-align: center;
}

.status-card {
  padding: 48rpx 32rpx;
  text-align: center;
  background: $color-primary-light;
  margin-bottom: 24rpx;
}

.status-icon {
  font-size: 64rpx;
  margin-bottom: 16rpx;
}

.status-title {
  display: block;
  font-size: 36rpx;
  font-weight: 700;
  color: $color-text;
}

.status-desc {
  display: block;
  margin-top: 12rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
  line-height: 1.6;
}

.form {
  padding: 32rpx 28rpx;
}

.field-label {
  display: block;
  font-size: 26rpx;
  color: $color-text-secondary;
  margin-bottom: 12rpx;
}

.field-input {
  width: 100%;
  height: 88rpx;
  padding: 0 24rpx;
  border: 1rpx solid $color-border;
  border-radius: $radius-button;
  font-size: 28rpx;
  color: $color-text;
  box-sizing: border-box;
  margin-bottom: 32rpx;
}

.submit-btn {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
}

.contact-link {
  display: block;
  text-align: center;
  margin-top: 48rpx;
  font-size: 28rpx;
  color: $color-primary;
}
</style>
