<template>
  <view class="page">
    <view class="head card">
      <text class="head-title">待人工确认</text>
      <text class="head-desc">{{ from }} 至 {{ to }} · 共 {{ total }} 条</text>
      <scroll-view scroll-x class="chips-scroll" :show-scrollbar="false">
        <view class="chips">
          <view
            class="chip"
            :class="{ active: allChatsSelected }"
            @tap="selectAllChats"
          >
            <text>全部</text>
          </view>
          <view
            v-for="chip in chatChips"
            :key="chip.id"
            class="chip"
            :class="{ active: isChatSelected(chip.id) }"
            @tap="selectChat(chip.id)"
          >
            <text>{{ chip.label }}</text>
          </view>
        </view>
      </scroll-view>
    </view>

    <view v-if="loading" class="state-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="!orders.length" class="state-wrap card">
      <text class="empty-title">暂无待确认</text>
      <text class="empty-hint">今日解析订单均已确认</text>
    </view>

    <view v-else class="list">
      <view v-for="group in groupedOrders" :key="group.message_id" class="item card">
        <view class="item-head">
          <view class="buyer-line">
            <image
              v-if="avatarUrl(group.lines[0])"
              class="avatar"
              :src="avatarUrl(group.lines[0])"
              mode="aspectFill"
            />
            <view v-else class="avatar avatar--ph" />
            <view class="buyer-meta">
              <text class="buyer-name">{{ group.buyer_nickname }}</text>
              <text class="chat-name">{{ group.chat_name }}</text>
            </view>
          </view>
          <text class="time">{{ formatTime(group.message_at) }}</text>
        </view>

        <view class="quote-box">
          <text class="quote">{{ group.raw_text || '（无原文）' }}</text>
        </view>

        <view v-for="line in group.lines" :key="line.id" class="line-block">
          <view class="info-row">
            <text class="info-product">{{ formatOrderProductName(line.product_name, line.spec) }}</text>
            <text class="info-qty">{{ formatQuantity(line.quantity, line.unit) }}</text>
            <text class="info-conf">{{ confidencePercent(line) }}%</text>
          </view>

          <view class="actions">
            <button
              class="btn-approve"
              :loading="approvingId === line.id"
              @tap="confirmApprove(line)"
            >
              确认无误
            </button>
            <button class="btn-secondary" @tap="openEdit(line)">编辑</button>
            <button class="btn-danger" @tap="confirmDelete(line)">删除</button>
          </view>
        </view>
      </view>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { fetchSubscriptions } from '@/api/subscription'
import { approveOrderLine, deleteOrderLine, fetchPendingOrderLines } from '@/api/stats'
import type { OrderLine } from '@/types/business'
import { toastApiError } from '@/utils/api-helpers'
import { resolveAvatarUrl } from '@/utils/avatar'
import { getPresetRange, pad2 } from '@/utils/date'
import { formatQuantity } from '@/utils/format-quantity'
import { formatOrderProductName } from '@/utils/format-order-product'
import { chatDisplayName, sortSubscriptionsForFilter } from '@/utils/chat-display'

const loading = ref(true)
const orders = ref<OrderLine[]>([])
const total = ref(0)
const selectedChatIds = ref<string[]>([])
const chatChips = ref<{ id: string; label: string }[]>([])
const approvingId = ref('')

type PendingGroup = {
  message_id: string
  buyer_nickname: string
  chat_name: string
  message_at: string
  raw_text: string
  lines: OrderLine[]
}

const groupedOrders = computed((): PendingGroup[] => {
  const order: string[] = []
  const map = new Map<string, PendingGroup>()
  for (const item of orders.value) {
    const key = item.message_id || item.id
    if (!map.has(key)) {
      map.set(key, {
        message_id: key,
        buyer_nickname: item.buyer_nickname,
        chat_name: item.chat_name || '',
        message_at: item.message_at,
        raw_text: item.raw_text || '',
        lines: [],
      })
      order.push(key)
    }
    map.get(key)!.lines.push(item)
  }
  return order.map((k) => map.get(k)!)
})

const allChatsSelected = computed(() => {
  const all = chatChips.value.map((c) => c.id)
  return (
    all.length > 0 &&
    selectedChatIds.value.length === all.length &&
    all.every((id) => selectedChatIds.value.includes(id))
  )
})

function isChatSelected(chatId: string) {
  return !allChatsSelected.value && selectedChatIds.value.length === 1 && selectedChatIds.value[0] === chatId
}

const { from, to } = getPresetRange('today')

onShow(() => {
  initChips().then(() => loadList())
})

onPullDownRefresh(async () => {
  try {
    await loadList({ silent: true, sync: true })
  } finally {
    uni.stopPullDownRefresh()
  }
})

async function initChips() {
  const subs = sortSubscriptionsForFilter(await fetchSubscriptions())
  const validIds = new Set(subs.map((s) => s.chat_id))
  chatChips.value = subs.map((s) => ({
    id: s.chat_id,
    label: chatDisplayName(s),
  }))
  selectedChatIds.value = selectedChatIds.value.filter((id) => validIds.has(id))
  if (!selectedChatIds.value.length) {
    selectedChatIds.value = subs.map((s) => s.chat_id)
  }
}

async function loadList(options?: { silent?: boolean; sync?: boolean }) {
  if (!selectedChatIds.value.length) {
    orders.value = []
    total.value = 0
    loading.value = false
    return
  }
  if (!options?.silent) loading.value = true
  try {
    const res = await fetchPendingOrderLines({
      chat_ids: selectedChatIds.value,
      from,
      to,
      sync: options?.sync === true,
    })
    orders.value = res.items
    total.value = res.total
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!options?.silent) loading.value = false
  }
}

function selectChat(id: string) {
  selectedChatIds.value = [id]
  loadList()
}

function selectAllChats() {
  const all = chatChips.value.map((c) => c.id)
  if (!all.length) return
  selectedChatIds.value = [...all]
  loadList()
}

function avatarUrl(item: OrderLine) {
  return resolveAvatarUrl(item.buyer_avatar_url)
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

function confidenceScore(item: OrderLine) {
  if (typeof item.confidence_score === 'number') return item.confidence_score
  return 0.42
}

function confidencePercent(item: OrderLine) {
  return Math.round(confidenceScore(item) * 100)
}

function openEdit(item: OrderLine) {
  uni.navigateTo({ url: `/pages/stats/order-edit?id=${item.id}` })
}

function confirmApprove(item: OrderLine) {
  uni.showModal({
    title: '确认订单',
    content: `确认「${item.buyer_nickname}」的 ${item.product_name} ${formatQuantity(item.quantity, item.unit)} 识别无误？`,
    success: async (res) => {
      if (!res.confirm) return
      approvingId.value = item.id
      try {
        await approveOrderLine(item.id)
        uni.showToast({ title: '已确认', icon: 'success' })
        orders.value = orders.value.filter((o) => o.id !== item.id)
        total.value = orders.value.length
      } catch (e) {
        toastApiError(e, '操作失败')
      } finally {
        approvingId.value = ''
      }
    },
  })
}

function confirmDelete(item: OrderLine) {
  uni.showModal({
    title: '删除订单',
    content: `确定删除「${item.buyer_nickname}」的 ${item.product_name}？`,
    confirmColor: '#d81e1e',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await deleteOrderLine(item.id)
        uni.showToast({ title: '已删除', icon: 'success' })
        orders.value = orders.value.filter((o) => o.id !== item.id)
        total.value = orders.value.length
      } catch (e) {
        toastApiError(e, '删除失败')
      }
    },
  })
}
</script>

<style lang="scss" scoped>
.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 48rpx;
  box-sizing: border-box;
}

.head {
  padding: 28rpx;
  margin-bottom: 20rpx;
}

.head-title {
  display: block;
  font-size: 32rpx;
  font-weight: 600;
  color: $color-text;
}

.head-desc {
  display: block;
  margin-top: 8rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.chips-scroll {
  margin-top: 20rpx;
  width: 100%;
  white-space: nowrap;
}

.chips {
  display: inline-flex;
  gap: 12rpx;
}

.chip {
  display: inline-flex;
  padding: 10rpx 20rpx;
  border-radius: 999rpx;
  border: 1rpx solid $color-border;
  font-size: 24rpx;
  color: $color-text;

  &.active {
    background: $color-primary;
    border-color: $color-primary;
    color: #fff;
  }
}

.state-wrap {
  padding: 80rpx 48rpx;
  text-align: center;
}

.empty-title {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.empty-hint {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.item {
  padding: 24rpx 24rpx 20rpx;
  border-left: 8rpx solid $color-danger;
}

.item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
}

.buyer-line {
  display: flex;
  align-items: center;
  gap: 16rpx;
  flex: 1;
  min-width: 0;
}

.avatar {
  width: 72rpx;
  height: 72rpx;
  border-radius: 50%;
  flex-shrink: 0;
  background: $color-page;

  &--ph {
    border: 1rpx solid $color-border;
  }
}

.buyer-meta {
  min-width: 0;
}

.buyer-name {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-name {
  display: block;
  margin-top: 4rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.time {
  flex-shrink: 0;
  font-size: 22rpx;
  color: $color-text-secondary;
  text-align: right;
}

.quote-box {
  margin-top: 20rpx;
  padding: 20rpx;
  background: $color-page;
  border-radius: 12rpx;
}

.quote {
  font-size: 28rpx;
  color: $color-text;
  line-height: 1.55;
  word-break: break-all;
}

.line-block {
  margin-top: 16rpx;
  padding-top: 8rpx;
  border-top: 1rpx solid $color-border;

  &:first-of-type {
    margin-top: 20rpx;
    padding-top: 0;
    border-top: none;
  }
}

.info-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
  padding: 12rpx 0;
}

.info-product {
  flex: 1;
  min-width: 0;
  font-size: 26rpx;
  font-weight: 600;
  color: $color-text;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.info-qty {
  flex-shrink: 0;
  font-size: 26rpx;
  font-weight: 600;
  color: $color-danger;
}

.info-conf {
  flex-shrink: 0;
  min-width: 72rpx;
  text-align: right;
  font-size: 24rpx;
  color: $color-danger;
}

.actions {
  margin-top: 20rpx;
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.btn-approve,
.btn-secondary,
.btn-danger {
  flex: 1;
  margin: 0;
  padding: 0;
  height: 72rpx;
  line-height: 72rpx;
  font-size: 26rpx;
  border-radius: 12rpx;
  border: none;

  &::after {
    border: none;
  }
}

.btn-approve {
  color: #fff;
  background: $color-primary;
}

.btn-secondary {
  color: $color-primary;
  background: $color-primary-light;
}

.btn-danger {
  color: $color-danger;
  background: #fff5f5;
}
</style>
