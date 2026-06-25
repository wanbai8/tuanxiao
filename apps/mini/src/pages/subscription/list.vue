<template>
  <view class="page">
    <view class="actions">
      <button class="btn-add btn-primary" @tap="goSearch">+ 添加订阅</button>
      <button class="btn-broadcast" @tap="goCompose">批量群发</button>
    </view>

    <view class="section-head">
      <text class="section-title">我的订阅 ({{ subscriptions.length }})</text>
    </view>

    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="subscriptions.length" class="sub-list">
      <view v-for="item in subscriptions" :key="item.id" class="sub-card card">
        <view class="sub-main" @tap="noop">
          <view class="sub-top">
            <view class="sub-name-wrap">
              <text class="sub-name">{{ chatDisplayName(item) }}</text>
              <text v-if="item.short_name" class="sub-full-name">{{ item.name }}</text>
            </view>
            <view class="status-tag" :class="item.status">
              <view class="status-dot" />
              <text>{{ statusLabel(item.status) }}</text>
            </view>
          </view>
          <text class="sub-meta">最近消息 {{ formatDateTime(item.last_message_at) }}</text>
          <text class="sub-preview">{{ item.last_message_preview }}</text>
        </view>
        <view v-if="catalogSyncMaster" class="sub-sync-row" @tap.stop>
          <text class="sub-sync-label">产品自动同步</text>
          <switch
            :checked="chatCatalogSyncOn(item)"
            color="#07c160"
            @change="(e) => onChatCatalogSync(item, e)"
          />
        </view>
        <view class="sub-actions">
          <view class="sub-edit" @tap="openShortNameEdit(item)">
            <text>编辑简称</text>
          </view>
          <view class="sub-cancel" @tap="confirmCancel(item)">
            <text>取消订阅</text>
          </view>
        </view>
      </view>
    </view>

    <view v-else class="empty card">
      <text class="empty-title">还没有订阅群聊</text>
      <text class="empty-desc">添加订阅后，系统将自动采集群消息并解析接龙</text>
      <button class="empty-btn btn-primary" @tap="goSearch">添加第一个群聊</button>
    </view>

    <view v-if="broadcasts.length" class="broadcast-section">
      <view class="section-head">
        <text class="section-title">最近群发</text>
        <text class="section-link" @tap="goHistory">查看全部 ›</text>
      </view>
      <view class="broadcast-list card">
        <view
          v-for="item in broadcasts"
          :key="item.id"
          class="broadcast-item"
          @tap="goHistory"
        >
          <text class="broadcast-time">{{ formatShortBroadcast(item.sent_at) }}</text>
          <text class="broadcast-meta">{{ item.group_count }}个群 · {{ broadcastStatus(item.status) }}</text>
        </view>
      </view>
    </view>

    <view class="safe-bottom" />

    <view v-if="editing" class="modal-mask" @tap="closeShortNameEdit">
      <view class="modal card" @tap.stop>
        <text class="modal-title">设置群简称</text>
        <text class="modal-hint">全称：{{ editing.name }}</text>
        <input
          v-model="editShortName"
          class="modal-input"
          maxlength="64"
          placeholder="如：云门苑（用于搜索与筛选展示）"
          :focus="editing !== null"
        />
        <view class="modal-actions">
          <button class="modal-btn" @tap="closeShortNameEdit">取消</button>
          <button class="modal-btn primary" :loading="savingShortName" @tap="saveShortName">
            保存
          </button>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { fetchRecentBroadcasts } from '@/api/broadcast'
import { fetchCatalogSyncSettings } from '@/api/catalog'
import {
  cancelSubscription,
  fetchSubscriptions,
  updateChatShortName,
  updateSubscriptionCatalogAutoSync,
} from '@/api/subscription'
import { toastApiError } from '@/utils/api-helpers'
import { chatDisplayName } from '@/utils/chat-display'
import type { BroadcastRecord, Subscription } from '@/types/business'
import { formatDateTime } from '@/utils/date'

const loading = ref(true)
const subscriptions = ref<Subscription[]>([])
const broadcasts = ref<BroadcastRecord[]>([])
const editing = ref<Subscription | null>(null)
const editShortName = ref('')
const savingShortName = ref(false)
const catalogSyncMaster = ref(false)

function chatCatalogSyncOn(item: Subscription) {
  return item.catalog_auto_sync !== false
}

async function onChatCatalogSync(item: Subscription, e: { detail: { value: boolean } }) {
  const next = Boolean(e.detail.value)
  try {
    const updated = await updateSubscriptionCatalogAutoSync(item.chat_id, next)
    const idx = subscriptions.value.findIndex((s) => s.id === item.id)
    if (idx >= 0) subscriptions.value[idx] = updated
  } catch (err) {
    toastApiError(err, '设置失败')
    await loadData({ silent: true })
  }
}

onShow(() => loadData())

onPullDownRefresh(async () => {
  try {
    await loadData({ sync: true, silent: true })
  } finally {
    uni.stopPullDownRefresh()
  }
})

async function loadData(options?: { sync?: boolean; silent?: boolean }) {
  if (!options?.silent) loading.value = true
  try {
    const [subs, bc, syncSettings] = await Promise.all([
      fetchSubscriptions(options?.sync),
      fetchRecentBroadcasts(3),
      fetchCatalogSyncSettings().catch(() => ({ enabled: false })),
    ])
    subscriptions.value = subs
    broadcasts.value = bc
    catalogSyncMaster.value = Boolean(syncSettings.enabled)
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!options?.silent) loading.value = false
  }
}

function statusLabel(status: Subscription['status']) {
  return status === 'collecting' ? '采集中' : '已开启'
}

function broadcastStatus(status: BroadcastRecord['status']) {
  if (status === 'success') return '全部成功'
  if (status === 'partial') return '部分成功'
  return '发送失败'
}

function formatShortBroadcast(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const m = d.getMonth() + 1
  const day = d.getDate()
  const h = d.getHours()
  const min = d.getMinutes()
  return `${m < 10 ? '0' + m : m}-${day < 10 ? '0' + day : day} ${h < 10 ? '0' + h : h}:${min < 10 ? '0' + min : min}`
}

function confirmCancel(item: Subscription) {
  uni.showModal({
    title: '取消订阅',
    content: `确定取消订阅「${chatDisplayName(item)}」？`,
    confirmColor: '#D81E1E',
    success: async (res) => {
      if (!res.confirm) return
      await cancelSubscription(item.id)
      uni.showToast({ title: '已取消订阅', icon: 'success' })
      await loadData()
    },
  })
}

function goSearch() {
  uni.navigateTo({ url: '/pages/subscription/search' })
}

function goCompose() {
  uni.navigateTo({ url: '/pages/broadcast/compose' })
}

function goHistory() {
  uni.navigateTo({ url: '/pages/broadcast/history' })
}

function noop() {}

function openShortNameEdit(item: Subscription) {
  editing.value = item
  editShortName.value = item.short_name || ''
}

function closeShortNameEdit() {
  editing.value = null
  editShortName.value = ''
}

async function saveShortName() {
  if (!editing.value) return
  savingShortName.value = true
  try {
    const updated = await updateChatShortName(editing.value.chat_id, editShortName.value.trim())
    const idx = subscriptions.value.findIndex((s) => s.chat_id === updated.chat_id)
    if (idx >= 0) subscriptions.value[idx] = updated
    uni.showToast({ title: '已保存', icon: 'success' })
    closeShortNameEdit()
  } catch (e) {
    toastApiError(e, '保存失败')
  } finally {
    savingShortName.value = false
  }
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  box-sizing: border-box;
}

.actions {
  display: flex;
  gap: 16rpx;
}

.btn-add {
  flex: 1;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 28rpx;
  margin: 0;
  padding: 0;
}

.btn-broadcast {
  flex: 1;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 28rpx;
  margin: 0;
  padding: 0;
  background: #fff;
  color: $color-danger;
  border: 2rpx solid $color-danger;
  border-radius: $radius-button;

  &::after {
    border: none;
  }
}

.section-head {
  margin: 32rpx 0 16rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8rpx;
}

.loading-wrap {
  padding: 48rpx;
  text-align: center;
}

.sub-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.sub-card {
  padding: 0;
  overflow: hidden;
}

.sub-main {
  padding: 28rpx;
}

.sub-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16rpx;
}

.sub-name-wrap {
  flex: 1;
  min-width: 0;
}

.sub-name {
  display: block;
  font-size: 28rpx;
  font-weight: 600;
  color: $color-text;
  line-height: 1.4;
}

.sub-full-name {
  display: block;
  margin-top: 4rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-tag {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 22rpx;
  padding: 6rpx 12rpx;
  border-radius: 999rpx;
  flex-shrink: 0;

  &.active {
    background: rgba($color-primary, 0.12);
    color: $color-primary;
    .status-dot { background: $color-primary; }
  }

  &.collecting {
    background: rgba($color-wechat, 0.12);
    color: $color-wechat;
    .status-dot { background: $color-wechat; }
  }
}

.status-dot {
  width: 10rpx;
  height: 10rpx;
  border-radius: 50%;
}

.sub-meta {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.sub-preview {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sub-sync-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16rpx;
  padding-top: 16rpx;
  border-top: 1rpx solid $color-border;
}

.sub-sync-label {
  font-size: 24rpx;
  color: $color-text-secondary;
}

.sub-actions {
  display: flex;
  border-top: 1rpx solid $color-border;
}

.sub-edit,
.sub-cancel {
  flex: 1;
  padding: 20rpx;
  text-align: center;
  font-size: 26rpx;

  &:active {
    background: $color-primary-light;
  }
}

.sub-edit {
  color: $color-primary;
  border-right: 1rpx solid $color-border;
}

.sub-cancel {
  color: $color-danger;

  &:active {
    background: #fff0f0;
  }
}

.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48rpx;
  z-index: 100;
}

.modal {
  width: 100%;
  padding: 32rpx;
}

.modal-title {
  display: block;
  font-size: 32rpx;
  font-weight: 600;
  color: $color-text;
}

.modal-hint {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.5;
}

.modal-input {
  margin-top: 24rpx;
  padding: 20rpx;
  border: 1rpx solid $color-border;
  border-radius: $radius-button;
  font-size: 28rpx;
}

.modal-actions {
  margin-top: 28rpx;
  display: flex;
  gap: 16rpx;
}

.modal-btn {
  flex: 1;
  height: 72rpx;
  line-height: 72rpx;
  font-size: 28rpx;
  margin: 0;
  background: #fff;
  color: $color-text;

  &.primary {
    background: $color-primary;
    color: #fff;
  }

  &::after {
    border: none;
  }
}

.empty {
  margin-top: 16rpx;
  padding: 64rpx 48rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.empty-title {
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.empty-desc {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.6;
}

.empty-btn {
  margin-top: 32rpx;
  width: 320rpx;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
}

.broadcast-section {
  margin-top: 16rpx;
}

.broadcast-list {
  padding: 0;
  overflow: hidden;
}

.broadcast-item {
  padding: 28rpx;
  border-bottom: 1rpx solid $color-border;
  display: flex;
  justify-content: space-between;
  align-items: center;

  &:last-child {
    border-bottom: none;
  }

  &:active {
    background: $color-primary-light;
  }
}

.broadcast-time {
  font-size: 28rpx;
  color: $color-text;
}

.broadcast-meta {
  font-size: 24rpx;
  color: $color-text-secondary;
}
</style>
