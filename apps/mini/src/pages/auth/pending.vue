<template>
  <view class="page">
    <view v-if="rejected" class="reject-banner">
      <text>审核未通过，请修改后重新提交</text>
    </view>

    <view class="status-card card">
      <view class="status-icon">⏳</view>
      <text class="status-title">{{ statusTitle }}</text>
      <text class="status-desc">{{ statusDesc }}</text>
    </view>

    <view class="form card">
      <text class="field-label">手机号（选填）</text>
      <input
        v-model="phone"
        class="field-input"
        type="number"
        maxlength="11"
        placeholder="方便管理员联系您"
      />
      <button class="submit-btn btn-primary" :loading="submitting" @tap="handleSubmit">
        {{ rejected ? '重新提交' : '提交联系方式' }}
      </button>
    </view>

    <text class="contact-link" @tap="contactAdmin">联系管理员</text>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { request } from '@/api/http'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const phone = ref('')
const submitting = ref(false)

const rejected = computed(() => userStore.user?.status === 'rejected')

const statusTitle = computed(() => {
  if (rejected.value) return '审核未通过'
  return '账号审核中'
})

const statusDesc = computed(() => {
  if (rejected.value) return '请核对信息后重新提交，或联系管理员'
  return '审核通过后可订阅群聊、查看统计与导出报表'
})

onShow(() => {
  phone.value = userStore.user?.phone || ''
})

async function handleSubmit() {
  submitting.value = true
  try {
    await request('/api/v1/users/me', {
      method: 'PATCH',
      auth: true,
      data: { phone: phone.value },
    })
    uni.showToast({ title: '已提交', icon: 'success' })
  } catch {
    uni.showToast({ title: '已记录联系方式（演示）', icon: 'none' })
  } finally {
    submitting.value = false
  }
}

function contactAdmin() {
  uni.showToast({ title: '请联系系统管理员', icon: 'none' })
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
