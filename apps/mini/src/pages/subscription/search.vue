<template>
  <view class="page">
    <view class="search-wrap card">
      <text class="search-icon">🔍</text>
      <input
        v-model="keyword"
        class="search-input"
        placeholder="搜索群名称或简称，如：云门苑"
        confirm-type="search"
        @confirm="loadChats"
        @input="onSearchInput"
      />
    </view>

    <view v-if="loading" class="state"><text class="text-secondary">搜索中…</text></view>

    <view v-else-if="!keyword.trim()" class="state empty-hint">
      <text class="empty-title">输入群名称或简称搜索</text>
      <text class="empty-desc">可匹配群全称或你已设置的简称，默认不加载全部</text>
    </view>

    <view v-else-if="!chats.length" class="state empty-hint">
      <text class="empty-title">未找到匹配的群</text>
      <text class="empty-desc">请换个关键词，或确认该群在最近微信会话中</text>
    </view>

    <view v-else class="list">
      <view
        v-for="item in chats"
        :key="item.chat_id"
        class="chat-item card"
        :class="{ disabled: item.subscribed }"
        @tap="toggleSelect(item)"
      >
        <view class="checkbox" :class="{ checked: isSelected(item), disabled: item.subscribed }">
          <text v-if="isSelected(item)" class="check">✓</text>
        </view>
        <view class="chat-body">
          <view class="chat-top">
            <view class="chat-title-row">
              <text class="chat-name">{{ chatDisplayName(item) }}</text>
              <text v-if="item.subscribed" class="tag-subscribed">已订阅</text>
            </view>
            <text v-if="item.short_name && item.short_name !== item.name" class="chat-full-name">
              {{ item.name }}
            </text>
          </view>
          <text class="chat-preview">最近：{{ item.last_message_preview }}</text>
        </view>
      </view>
    </view>

    <view class="footer safe-bottom">
      <text class="selected-count">已选 {{ selectedIds.length }} 个群</text>
      <view class="slider-row">
        <text class="slider-label">历史回补 {{ backfillDays }} 天</text>
        <slider
          :value="backfillDays"
          :min="0"
          :max="30"
          activeColor="#C58E4B"
          backgroundColor="#E8E8E8"
          block-size="20"
          @change="onSliderChange"
        />
      </view>
      <button class="submit-btn btn-primary" :loading="submitting" @tap="handleSubmit">
        确认订阅
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { createSubscriptions, searchAvailableChats } from '@/api/subscription'
import { toastApiError } from '@/utils/api-helpers'
import { chatDisplayName } from '@/utils/chat-display'
import type { AvailableChat } from '@/types/business'

const keyword = ref('')
const loading = ref(false)
const submitting = ref(false)
const chats = ref<AvailableChat[]>([])
const selectedIds = ref<string[]>([])
const backfillDays = ref(7)
let searchTimer: ReturnType<typeof setTimeout> | null = null

async function loadChats() {
  const q = keyword.value.trim()
  if (!q) {
    chats.value = []
    loading.value = false
    return
  }
  loading.value = true
  try {
    chats.value = await searchAvailableChats(q)
  } catch (e) {
    toastApiError(e, '搜索失败')
    chats.value = []
  } finally {
    loading.value = false
  }
}

function onSearchInput() {
  const q = keyword.value.trim()
  if (!q) {
    if (searchTimer) clearTimeout(searchTimer)
    chats.value = []
    loading.value = false
    return
  }
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(loadChats, 400)
}

function isSelected(item: AvailableChat) {
  return selectedIds.value.includes(item.chat_id)
}

function toggleSelect(item: AvailableChat) {
  if (item.subscribed) return
  const idx = selectedIds.value.indexOf(item.chat_id)
  if (idx >= 0) selectedIds.value.splice(idx, 1)
  else selectedIds.value.push(item.chat_id)
}

function onSliderChange(e: { detail: { value: number } }) {
  backfillDays.value = e.detail.value
}

async function handleSubmit() {
  if (!selectedIds.value.length) {
    uni.showToast({ title: '请选择要订阅的群', icon: 'none' })
    return
  }
  submitting.value = true
  try {
    await createSubscriptions(selectedIds.value, backfillDays.value)
    uni.showToast({ title: '订阅成功', icon: 'success' })
    setTimeout(() => uni.navigateBack(), 500)
  } finally {
    submitting.value = false
  }
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 320rpx;
}

.search-wrap {
  display: flex;
  align-items: center;
  gap: 16rpx;
  padding: 20rpx 24rpx;
  margin-bottom: 16rpx;
}

.search-icon {
  font-size: 32rpx;
  opacity: 0.5;
}

.search-input {
  flex: 1;
  font-size: 28rpx;
  color: $color-text;
}

.state {
  padding: 80rpx 40rpx;
  text-align: center;
}

.empty-hint {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.empty-title {
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.empty-desc {
  font-size: 26rpx;
  color: $color-text-secondary;
  line-height: 1.5;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.chat-item {
  display: flex;
  gap: 20rpx;
  padding: 28rpx;

  &.disabled {
    opacity: 0.75;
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
  margin-top: 4rpx;

  &.checked {
    background: $color-primary;
    border-color: $color-primary;
  }

  &.disabled {
    background: $color-bg;
  }
}

.check {
  color: #fff;
  font-size: 22rpx;
}

.chat-body {
  flex: 1;
  min-width: 0;
}

.chat-top {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4rpx;
}

.chat-title-row {
  display: flex;
  align-items: flex-start;
  gap: 12rpx;
  width: 100%;
}

.chat-name {
  flex: 1;
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;
  line-height: 1.4;
}

.chat-full-name {
  font-size: 22rpx;
  color: $color-text-secondary;
}

.tag-subscribed {
  font-size: 22rpx;
  color: $color-primary;
  border: 1rpx solid $color-primary;
  padding: 4rpx 12rpx;
  border-radius: 6rpx;
  flex-shrink: 0;
}

.chat-preview {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  background: #fff;
  border-top: 1rpx solid $color-border;
  padding: 24rpx;
  padding-bottom: calc(24rpx + env(safe-area-inset-bottom));
  box-shadow: 0 -4rpx 24rpx rgba(0, 0, 0, 0.04);
}

.selected-count {
  font-size: 28rpx;
  color: $color-text;
  font-weight: 500;
}

.slider-row {
  margin: 20rpx 0;
}

.slider-label {
  display: block;
  font-size: 24rpx;
  color: $color-text-secondary;
  margin-bottom: 8rpx;
}

.submit-btn {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
}
</style>
