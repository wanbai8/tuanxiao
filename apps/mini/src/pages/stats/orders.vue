<template>
  <view class="page">
    <view v-if="statsStale" class="stale-banner">
      <text class="stale-text">统计表已过期，删改后请重新生成</text>
      <button class="stale-btn" :loading="regenerating" @tap="handleRegenerate">重新生成</button>
    </view>

    <view class="head card">
      <text class="head-title">订单明细</text>
      <text class="head-desc">
        {{ from }} 至 {{ to }} · 共 {{ total }} 条 · {{ buyerCount }} 人下单
        <text v-if="product"> · {{ product }}</text>
      </text>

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

      <view class="filter-row">
        <picker
          mode="selector"
          :range="productOptions"
          :value="productIndex"
          @change="onProductChange"
        >
          <view class="product-pill">
            <text>{{ productLabel }}</text>
            <text class="pill-arrow">▼</text>
          </view>
        </picker>
        <view class="sort-chips">
          <view
            class="sort-chip"
            :class="{ active: orderSource === '' }"
            @tap="setOrderSource('')"
          >
            <text>群接龙</text>
          </view>
          <view
            class="sort-chip"
            :class="{ active: orderSource === 'mini_shop' }"
            @tap="setOrderSource('mini_shop')"
          >
            <text>小程序</text>
          </view>
          <view
            v-if="orderSource === 'mini_shop'"
            class="sort-chip"
            :class="{ active: includeChildren }"
            @tap="includeChildren = !includeChildren; loadOrders()"
          >
            <text>含下级帮卖</text>
          </view>
          <view
            class="sort-chip"
            :class="{ active: sortBy === 'time' }"
            @tap="toggleSort('time')"
          >
            <text>按时间</text>
            <text v-if="sortBy === 'time'" class="sort-arrow">{{ sortDir === 'desc' ? '↓' : '↑' }}</text>
          </view>
          <view
            class="sort-chip"
            :class="{ active: sortBy === 'confidence' }"
            @tap="toggleSort('confidence')"
          >
            <text>按可信度</text>
            <text v-if="sortBy === 'confidence'" class="sort-arrow">{{ sortDir === 'desc' ? '↓' : '↑' }}</text>
          </view>
        </view>
      </view>
    </view>

    <view v-if="loading" class="state-wrap">
      <text class="text-secondary">同步并加载明细…</text>
    </view>

    <view v-else-if="!orders.length" class="state-wrap card">
      <text class="empty-title">暂无订单明细</text>
      <text class="empty-hint">调整筛选条件，或补录漏掉的订单</text>
      <button class="empty-btn btn-primary" @tap="openCreate">补录订单</button>
    </view>

    <view v-else class="list">
      <template v-for="group in orderGroups" :key="group.label || 'all'">
        <view v-if="group.label" class="group-label">
          <text>{{ group.label }}</text>
          <text class="group-count">{{ group.items.length }} 条</text>
        </view>

        <view
          v-for="item in group.items"
          :key="item.id"
          class="item card"
          :class="'trust-' + item.confidence"
        >
          <view class="item-head">
            <view class="buyer-line">
              <image
                v-if="avatarUrl(item)"
                class="avatar"
                :src="avatarUrl(item)"
                mode="aspectFill"
              />
              <view v-else class="avatar avatar--ph" />
              <view class="buyer-meta">
                <text class="buyer-name">{{ item.buyer_nickname }}</text>
                <text class="chat-name">{{ item.chat_name }}</text>
              </view>
            </view>
            <text class="time">{{ formatTime(item.message_at) }}</text>
          </view>

          <view class="quote-box">
            <text class="quote">{{ item.raw_text || '（无原文）' }}</text>
          </view>

          <view class="info-row" :class="{ 'info-row--editing': editingId === item.id }">
            <text class="info-product">{{ formatOrderProductName(item.product_name, item.spec) }}</text>
            <view v-if="editingId === item.id" class="inline-edit" @tap.stop>
              <view class="stepper">
                <text class="step-btn" @tap="changeEditQty(-1)">−</text>
                <input
                  v-model="editDraft.quantity"
                  class="qty-input"
                  type="digit"
                  @tap.stop
                />
                <text class="step-btn" @tap="changeEditQty(1)">+</text>
              </view>
              <input
                v-model="editDraft.unit"
                class="unit-input"
                placeholder="单位"
                @tap.stop
              />
            </view>
            <template v-else>
              <text class="info-qty">{{ formatQuantity(item.quantity, item.unit) }}</text>
              <text class="info-conf" :class="item.confidence">
                {{ confidenceLabel(item.confidence) }} {{ confidencePercent(item) }}%
              </text>
            </template>
          </view>

          <view class="actions">
            <template v-if="editingId === item.id">
              <button
                class="btn-approve"
                :loading="savingId === item.id"
                @tap="saveInlineEdit(item)"
              >
                保存
              </button>
              <button class="btn-secondary" @tap="cancelInlineEdit">取消</button>
            </template>
            <template v-else>
              <button
                v-if="needsReview(item)"
                class="btn-approve"
                :loading="approvingId === item.id"
                @tap="confirmApprove(item)"
              >
                确认无误
              </button>
              <button class="btn-secondary" @tap="startInlineEdit(item)">编辑</button>
              <button class="btn-danger" @tap="confirmDelete(item)">删除</button>
            </template>
          </view>
        </view>
      </template>
    </view>

    <view class="footer safe-bottom">
      <button class="footer-btn outline" @tap="loadOrders({ sync: true })">刷新</button>
      <button class="footer-btn primary" @tap="openCreate">补录订单</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onPullDownRefresh, onLoad, onShow } from '@dcloudio/uni-app'
import { fetchSubscriptions } from '@/api/subscription'
import {
  approveOrderLine,
  deleteOrderLine,
  fetchOrderLines,
  patchOrderLine,
  regenerateStats,
} from '@/api/stats'
import { useStatsFilterStore } from '@/stores/stats-filter'
import type { OrderLine } from '@/types/business'
import { toastApiError } from '@/utils/api-helpers'
import { resolveAvatarUrl } from '@/utils/avatar'
import { pad2 } from '@/utils/date'
import { formatQuantity } from '@/utils/format-quantity'
import { formatOrderProductName } from '@/utils/format-order-product'
import { chatDisplayName, sortSubscriptionsForFilter } from '@/utils/chat-display'

const statsFilter = useStatsFilterStore()

const loading = ref(true)
const regenerating = ref(false)
const orders = ref<OrderLine[]>([])
const total = ref(0)
const statsStale = ref(false)
const selectedChatIds = ref<string[]>([])
const from = ref(statsFilter.from)
const to = ref(statsFilter.to)
const product = ref(statsFilter.product)
const productOptions = ref<string[]>(['全部商品'])
const chatChips = ref<{ id: string; label: string }[]>([])
const approvingId = ref('')
const editingId = ref('')
const savingId = ref('')
const editDraft = ref({ quantity: '1', unit: '份' })
type SortKey = 'time' | 'confidence'
const sortBy = ref<SortKey>('time')
const sortDir = ref<'asc' | 'desc'>('desc')
const orderSource = ref<'' | 'mini_shop'>('')
const includeChildren = ref(false)

const productIndex = computed(() => {
  const idx = productOptions.value.indexOf(product.value || '全部商品')
  return idx >= 0 ? idx : 0
})

const productLabel = computed(() => product.value || '全部商品')

const buyerCount = computed(() => new Set(orders.value.map((o) => o.buyer_nickname)).size)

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

function confidenceScore(item: OrderLine) {
  if (typeof item.confidence_score === 'number') return item.confidence_score
  const fallback: Record<OrderLine['confidence'], number> = {
    high: 0.92,
    medium: 0.65,
    low: 0.35,
    review: 0.42,
  }
  return fallback[item.confidence] ?? 0.5
}

const sortedOrders = computed(() => {
  const list = [...orders.value]
  const sign = sortDir.value === 'asc' ? 1 : -1
  list.sort((a, b) => {
    if (sortBy.value === 'time') {
      return sign * (new Date(a.message_at).getTime() - new Date(b.message_at).getTime())
    }
    return sign * (confidenceScore(a) - confidenceScore(b))
  })
  return list
})

const orderGroups = computed(() => {
  if (sortBy.value === 'confidence') {
    return [{ label: '', items: sortedOrders.value }]
  }
  const map = new Map<string, OrderLine[]>()
  for (const item of sortedOrders.value) {
    const label = dateGroupLabel(item.message_at)
    if (!map.has(label)) map.set(label, [])
    map.get(label)!.push(item)
  }
  const entries = [...map.entries()]
  entries.sort((a, b) => {
    const ta = new Date(a[1][0]?.message_at || 0).getTime()
    const tb = new Date(b[1][0]?.message_at || 0).getTime()
    return sortDir.value === 'desc' ? tb - ta : ta - tb
  })
  return entries.map(([label, items]) => ({ label, items }))
})

function toggleSort(key: SortKey) {
  if (sortBy.value === key) {
    sortDir.value = sortDir.value === 'desc' ? 'asc' : 'desc'
    return
  }
  sortBy.value = key
  sortDir.value = key === 'confidence' ? 'asc' : 'desc'
}

onLoad((query) => {
  if (query?.product) {
    product.value = decodeURIComponent(String(query.product))
    statsFilter.setProduct(product.value)
  }
  selectedChatIds.value = [...statsFilter.chatIds]
  from.value = statsFilter.from
  to.value = statsFilter.to
  statsStale.value = statsFilter.statsStale
})

onShow(() => {
  void (async () => {
    await initChips()
    await loadOrders()
  })()
})

onPullDownRefresh(async () => {
  try {
    await loadOrders({ silent: true, sync: true })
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

function selectChat(id: string) {
  selectedChatIds.value = [id]
  statsFilter.setChatIds([id])
  loadOrders()
}

function selectAllChats() {
  const all = chatChips.value.map((c) => c.id)
  if (!all.length) return
  selectedChatIds.value = [...all]
  statsFilter.setChatIds([...all])
  loadOrders()
}

function setOrderSource(source: '' | 'mini_shop') {
  orderSource.value = source
  if (source !== 'mini_shop') includeChildren.value = false
  loadOrders()
}

async function loadOrders(options?: { silent?: boolean; sync?: boolean }) {
  if (!options?.silent) loading.value = true
  editingId.value = ''
  const doSync =
    options?.sync ??
    false /* 明细是下钻只读；同步在统计页/query 已做过，默认不再阻塞拉微信 */
  try {
    const res = await fetchOrderLines({
      chat_ids: selectedChatIds.value,
      from: from.value,
      to: to.value,
      product: product.value || undefined,
      order_source: orderSource.value,
      include_children: includeChildren.value,
      sync: doSync && orderSource.value !== 'mini_shop',
    })
    orders.value = res.items
    total.value = res.total
    statsStale.value = res.stats_stale
    statsFilter.setStatsStale(res.stats_stale)
    productOptions.value = ['全部商品', ...res.products]
  } finally {
    if (!options?.silent) loading.value = false
  }
}

function avatarUrl(item: OrderLine) {
  return resolveAvatarUrl(item.buyer_avatar_url)
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

function dateGroupLabel(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '其他'
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const target = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  const diff = (today.getTime() - target.getTime()) / 86400000
  if (diff === 0) return '今天'
  if (diff === 1) return '昨天'
  return `${pad2(d.getMonth() + 1)}月${pad2(d.getDate())}日`
}

function confidenceLabel(c: OrderLine['confidence']) {
  const map = {
    high: '高',
    medium: '中',
    low: '低',
    review: '待确认',
  }
  return map[c] || '中'
}

function confidencePercent(item: OrderLine) {
  return Math.round(confidenceScore(item) * 100)
}

function onProductChange(e: { detail: { value: string | number } }) {
  const idx = Number(e.detail.value)
  const val = productOptions.value[idx] || '全部商品'
  product.value = val === '全部商品' ? '' : val
  statsFilter.setProduct(product.value)
  loadOrders()
}

function needsReview(item: OrderLine) {
  return item.confidence === 'review' || item.review_status === 'pending'
}

function confirmApprove(item: OrderLine) {
  uni.showModal({
    title: '确认订单',
    content: `确认「${item.buyer_nickname}」的 ${item.product_name} ${formatQuantity(item.quantity, item.unit)} 识别无误？`,
    success: async (res) => {
      if (!res.confirm || approvingId.value) return
      approvingId.value = item.id
      try {
        await approveOrderLine(item.id)
        statsStale.value = true
        statsFilter.setStatsStale(true)
        uni.showToast({ title: '已确认', icon: 'success' })
        await loadOrders()
      } finally {
        approvingId.value = ''
      }
    },
  })
}

function confirmDelete(item: OrderLine) {
  uni.showModal({
    title: '删除订单',
    content: `确定删除「${item.buyer_nickname}」的 ${item.product_name} ${formatQuantity(item.quantity, item.unit)}？`,
    confirmColor: '#d81e1e',
    success: async (res) => {
      if (!res.confirm) return
      await deleteOrderLine(item.id)
      statsStale.value = true
      statsFilter.setStatsStale(true)
      uni.showToast({ title: '已删除', icon: 'success' })
      await loadOrders()
    },
  })
}

async function handleRegenerate() {
  regenerating.value = true
  try {
    await regenerateStats({
      chat_ids: selectedChatIds.value,
      from: from.value,
      to: to.value,
      product: product.value || undefined,
    })
    statsStale.value = false
    statsFilter.setStatsStale(false)
    uni.showToast({ title: '统计已更新', icon: 'success' })
  } finally {
    regenerating.value = false
  }
}

function startInlineEdit(item: OrderLine) {
  editingId.value = item.id
  const q = item.quantity
  editDraft.value = {
    quantity: Number.isInteger(q) ? String(q) : String(parseFloat(Number(q).toFixed(3))),
    unit: item.unit?.trim() || '份',
  }
}

function cancelInlineEdit() {
  editingId.value = ''
}

function changeEditQty(delta: number) {
  const cur = parseFloat(String(editDraft.value.quantity))
  const base = Number.isFinite(cur) ? cur : 0
  const next = Math.max(0.001, base + delta)
  editDraft.value.quantity = Number.isInteger(next) ? String(next) : String(parseFloat(next.toFixed(3)))
}

async function saveInlineEdit(item: OrderLine) {
  const q = parseFloat(String(editDraft.value.quantity))
  if (!Number.isFinite(q) || q <= 0) {
    uni.showToast({ title: '请输入有效数量', icon: 'none' })
    return
  }
  const unit = (editDraft.value.unit || '份').trim()
  if (!unit) {
    uni.showToast({ title: '请输入单位', icon: 'none' })
    return
  }
  savingId.value = item.id
  try {
    const updated = await patchOrderLine(item.id, { quantity: q, unit })
    const idx = orders.value.findIndex((o) => o.id === item.id)
    if (idx >= 0) {
      orders.value[idx] = { ...orders.value[idx], ...updated }
    }
    statsStale.value = true
    statsFilter.setStatsStale(true)
    editingId.value = ''
    uni.showToast({ title: '已保存', icon: 'success' })
  } catch (e) {
    toastApiError(e, '保存失败')
  } finally {
    savingId.value = ''
  }
}

function openCreate() {
  uni.navigateTo({ url: '/pages/stats/order-edit?mode=create' })
}
</script>

<style lang="scss" scoped>
.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: calc(160rpx + env(safe-area-inset-bottom));
  box-sizing: border-box;
}

.stale-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
  padding: 20rpx 24rpx;
  margin-bottom: 16rpx;
  background: #fff0f0;
  border-radius: $radius-card;
  border: 1rpx solid rgba($color-danger, 0.2);
}

.stale-text {
  flex: 1;
  font-size: 26rpx;
  color: $color-danger;
}

.stale-btn {
  flex-shrink: 0;
  height: 56rpx;
  line-height: 56rpx;
  padding: 0 24rpx;
  margin: 0;
  font-size: 24rpx;
  color: #fff;
  background: $color-danger;
  border-radius: 999rpx;
  border: none;

  &::after {
    border: none;
  }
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

.filter-row {
  margin-top: 20rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
  flex-wrap: wrap;
}

.product-pill {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 24rpx;
  color: $color-primary;
  padding: 10rpx 20rpx;
  background: $color-primary-light;
  border-radius: 999rpx;
  max-width: 280rpx;

  text {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.pill-arrow {
  font-size: 18rpx;
  opacity: 0.7;
  flex-shrink: 0;
}

.sort-chips {
  display: flex;
  gap: 12rpx;
  flex-shrink: 0;
}

.sort-chip {
  display: inline-flex;
  align-items: center;
  gap: 6rpx;
  padding: 10rpx 20rpx;
  border-radius: 999rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  border: 1rpx solid $color-border;

  &.active {
    color: $color-primary;
    border-color: $color-primary;
    background: $color-primary-light;
  }
}

.sort-arrow {
  font-size: 22rpx;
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

.empty-btn {
  margin-top: 32rpx;
  width: 280rpx;
  height: 72rpx;
  line-height: 72rpx;
  font-size: 28rpx;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.group-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8rpx 4rpx 0;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.group-count {
  font-variant-numeric: tabular-nums;
}

.item {
  padding: 24rpx 24rpx 20rpx;
  border-left: 8rpx solid $color-border;

  &.trust-high {
    border-left-color: $trust-safe;
  }

  &.trust-medium {
    border-left-color: $trust-caution;
  }

  &.trust-low {
    border-left-color: $trust-warning;
  }

  &.trust-review {
    border-left-color: $trust-danger;
  }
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

.info-row {
  margin-top: 16rpx;
  display: flex;
  align-items: center;
  gap: 12rpx;
  padding: 16rpx 0;
  border-top: 1rpx solid $color-border;
  border-bottom: 1rpx solid $color-border;

  &--editing {
    flex-wrap: wrap;
    border-bottom-color: rgba($color-primary, 0.25);
    background: rgba($color-primary-light, 0.35);
    margin-left: -8rpx;
    margin-right: -8rpx;
    padding-left: 8rpx;
    padding-right: 8rpx;
    border-radius: 12rpx;
  }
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
  min-width: 120rpx;
  text-align: right;
  font-size: 24rpx;
  color: $color-text-secondary;

  &.high {
    color: #389e0d;
  }

  &.medium {
    color: #d48806;
  }

  &.low {
    color: #d46b08;
  }

  &.review {
    color: $trust-danger;
    font-weight: 600;
  }
}

.inline-edit {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12rpx;
  min-width: 0;
}

.stepper {
  display: flex;
  align-items: center;
  gap: 8rpx;
}

.step-btn {
  width: 52rpx;
  height: 52rpx;
  line-height: 52rpx;
  text-align: center;
  background: #fff;
  border-radius: 8rpx;
  font-size: 30rpx;
  color: $color-primary;
  border: 1rpx solid $color-border;
}

.qty-input {
  width: 88rpx;
  height: 52rpx;
  text-align: center;
  font-size: 28rpx;
  font-weight: 600;
  color: $color-danger;
  background: #fff;
  border-radius: 8rpx;
  border: 1rpx solid $color-border;
}

.unit-input {
  width: 100rpx;
  height: 52rpx;
  padding: 0 12rpx;
  font-size: 26rpx;
  text-align: center;
  background: #fff;
  border-radius: 8rpx;
  border: 1rpx solid $color-border;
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

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  gap: 16rpx;
  padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  background: #fff;
  border-top: 1rpx solid $color-border;
  box-shadow: 0 -4rpx 24rpx rgba(0, 0, 0, 0.04);
}

.footer-btn {
  flex: 1;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
  border-radius: $radius-button;
  border: none;
  margin: 0;
  padding: 0;

  &::after {
    border: none;
  }

  &.outline {
    background: #fff;
    color: $color-primary;
    border: 2rpx solid $color-primary;
  }

  &.primary {
    background: $color-primary;
    color: #fff;
  }
}
</style>
