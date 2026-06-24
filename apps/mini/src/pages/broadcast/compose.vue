<template>
  <view class="page">
    <view class="section card">
      <view class="section-head">
        <text class="section-title">选择群聊 ({{ selectedIds.length }}/{{ maxSelect }})</text>
        <text class="link" @tap="toggleAll">{{ allSelected ? '取消全选' : '全选' }}</text>
      </view>
      <view v-for="sub in subscriptions" :key="sub.id" class="check-row" @tap="toggleChat(sub.chat_id)">
        <view class="checkbox" :class="{ checked: selectedIds.includes(sub.chat_id) }">
          <text v-if="selectedIds.includes(sub.chat_id)" class="check">✓</text>
        </view>
        <text class="check-label">{{ chatDisplayName(sub) }}</text>
      </view>
    </view>

    <view class="section card">
      <view class="seg-tabs">
        <text class="seg-tab" :class="{ active: msgType === 'text' }" @tap="msgType = 'text'">文字</text>
        <text class="seg-tab" :class="{ active: msgType === 'image' }" @tap="msgType = 'image'">图片</text>
      </view>

      <textarea
        v-if="msgType === 'text'"
        v-model="content"
        class="textarea"
        placeholder="请输入群发内容…"
        maxlength="500"
      />
      <view v-else class="image-upload" @tap="pickImage">
        <image v-if="imagePath" :src="imagePath" class="preview" mode="aspectFill" />
        <view v-else class="upload-placeholder">
          <text class="plus">+</text>
          <text>上传图片</text>
        </view>
        <view v-if="imagePath" class="img-del" @tap.stop="imagePath = ''">×</view>
      </view>

      <text v-if="msgType === 'text'" class="counter">{{ content.length }}/500</text>
      <view class="tip-bar">发送间隔数秒，请勿频繁操作</view>
    </view>

    <view class="footer safe-bottom">
      <button class="send-btn" :loading="sending" @tap="handleSend">发送消息</button>
      <text class="history-link" @tap="goHistory">查看发送记录</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { createBroadcast } from '@/api/broadcast'
import { fetchSubscriptions } from '@/api/subscription'
import { uploadImage } from '@/api/upload'
import { toastApiError } from '@/utils/api-helpers'
import { chatDisplayName } from '@/utils/chat-display'
import type { Subscription } from '@/types/business'

const maxSelect = 20
const subscriptions = ref<Subscription[]>([])
const selectedIds = ref<string[]>([])
const msgType = ref<'text' | 'image'>('text')
const content = ref('')
const imagePath = ref('')
const sending = ref(false)

const allSelected = computed(
  () => subscriptions.value.length > 0 && selectedIds.value.length === subscriptions.value.length,
)

onShow(async () => {
  try {
    subscriptions.value = await fetchSubscriptions()
    if (!selectedIds.value.length) {
      selectedIds.value = subscriptions.value.map((s) => s.chat_id)
    }
  } catch (e) {
    toastApiError(e, '加载订阅失败')
  }
})

function toggleChat(id: string) {
  const idx = selectedIds.value.indexOf(id)
  if (idx >= 0) selectedIds.value.splice(idx, 1)
  else if (selectedIds.value.length < maxSelect) selectedIds.value.push(id)
}

function toggleAll() {
  if (allSelected.value) selectedIds.value = []
  else selectedIds.value = subscriptions.value.map((s) => s.chat_id)
}

function pickImage() {
  uni.chooseImage({
    count: 1,
    success: (res) => {
      imagePath.value = res.tempFilePaths[0]
    },
  })
}

async function handleSend() {
  if (!selectedIds.value.length) {
    uni.showToast({ title: '请选择群聊', icon: 'none' })
    return
  }
  if (msgType.value === 'text' && !content.value.trim()) {
    uni.showToast({ title: '请输入群发内容', icon: 'none' })
    return
  }
  if (msgType.value === 'image' && !imagePath.value) {
    uni.showToast({ title: '请上传图片', icon: 'none' })
    return
  }
  sending.value = true
  try {
    let imageUrl: string | undefined
    if (msgType.value === 'image') {
      const uploaded = await uploadImage(imagePath.value)
      imageUrl = uploaded.image_url
    }
    const job = await createBroadcast({
      chat_ids: selectedIds.value,
      type: msgType.value,
      content: msgType.value === 'text' ? content.value : '',
      image_url: imageUrl,
    })
    uni.redirectTo({ url: `/pages/broadcast/progress?jobId=${job.id}` })
  } catch (e) {
    toastApiError(e, '发送失败')
  } finally {
    sending.value = false
  }
}

function goHistory() {
  uni.navigateTo({ url: '/pages/broadcast/history' })
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 220rpx;
}

.section {
  padding: 28rpx;
  margin-bottom: 16rpx;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20rpx;
}

.section-title {
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;

  &::first-letter {
    color: $color-primary;
  }
}

.link {
  font-size: 26rpx;
  color: $color-primary;
}

.check-row {
  display: flex;
  align-items: center;
  gap: 16rpx;
  padding: 16rpx 0;
  border-bottom: 1rpx solid $color-border;

  &:last-child {
    border-bottom: none;
  }
}

.checkbox {
  width: 36rpx;
  height: 36rpx;
  border: 2rpx solid $color-border;
  border-radius: 8rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;

  &.checked {
    background: $color-primary;
    border-color: $color-primary;
  }
}

.check {
  color: #fff;
  font-size: 22rpx;
}

.check-label {
  flex: 1;
  font-size: 26rpx;
  color: $color-text;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.seg-tabs {
  display: flex;
  background: $color-bg;
  border-radius: 12rpx;
  padding: 6rpx;
  margin-bottom: 20rpx;
}

.seg-tab {
  flex: 1;
  text-align: center;
  padding: 16rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
  border-radius: 8rpx;

  &.active {
    background: $color-primary;
    color: #fff;
    font-weight: 500;
  }
}

.textarea {
  width: 100%;
  min-height: 240rpx;
  font-size: 28rpx;
  color: $color-text;
  line-height: 1.6;
}

.counter {
  display: block;
  text-align: right;
  font-size: 22rpx;
  color: $color-text-secondary;
  margin-top: 8rpx;
}

.tip-bar {
  margin-top: 20rpx;
  padding: 16rpx 20rpx;
  background: $color-primary-light;
  border-radius: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.image-upload {
  position: relative;
  min-height: 240rpx;
  border: 2rpx dashed $color-border;
  border-radius: 12rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}

.upload-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12rpx;
  color: $color-text-secondary;
  font-size: 26rpx;

  .plus {
    font-size: 48rpx;
    color: $color-primary;
    line-height: 1;
  }
}

.preview {
  width: 100%;
  height: 240rpx;
  border-radius: 12rpx;
}

.img-del {
  position: absolute;
  top: 12rpx;
  right: 12rpx;
  width: 40rpx;
  height: 40rpx;
  background: $color-danger;
  color: #fff;
  border-radius: 50%;
  text-align: center;
  line-height: 40rpx;
  font-size: 28rpx;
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

.send-btn {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  background: $color-danger;
  color: #fff;
  font-size: 30rpx;
  border-radius: $radius-button;
  border: none;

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
