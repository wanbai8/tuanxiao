<template>
  <view class="page-root">
    <view class="page-body">
    <view class="filter card">
      <text class="label">选择群聊</text>
      <scroll-view scroll-x class="chips-scroll" :show-scrollbar="false">
        <view class="chips">
          <view
            v-for="sub in sortedSubscriptions"
            :key="sub.chat_id"
            class="chip"
            :class="{ active: selectedIds.includes(sub.chat_id) }"
            @tap="toggleChat(sub.chat_id)"
          >
            <text class="chip-text">{{ chatDisplayName(sub) }}</text>
            <text
              v-if="selectedIds.includes(sub.chat_id)"
              class="chip-close"
              @tap.stop="removeChat(sub.chat_id)"
            >×</text>
          </view>
          <view class="chip chip-add" @tap="goAddSubscription">
            <text>+</text>
          </view>
        </view>
      </scroll-view>

      <view class="preset-tabs">
        <text
          v-for="tab in presetTabs"
          :key="tab.key"
          class="preset-tab"
          :class="{ active: preset === tab.key }"
          @tap="setPreset(tab.key)"
        >{{ tab.label }}</text>
      </view>

      <view class="date-range" @tap="pickCustomRange">
        <text>{{ from }} 至 {{ to }}</text>
        <text v-if="preset === 'custom'" class="date-edit">修改</text>
      </view>

      <view class="query-actions">
        <button
          class="query-btn btn-primary"
          :class="{ 'query-btn--progress': isParsing }"
          :loading="loading"
          :loading-text="loadingText"
          :disabled="isParsing"
          @tap="runQuery"
        >
          {{ queryBtnText }}
        </button>
        <button
          class="reset-btn"
          :loading="resetting"
          :disabled="loading || isParsing"
          @tap="handleReset"
        >
          重置
        </button>
      </view>
    </view>

    <view v-if="queried && (result.pending_review_count ?? 0) > 0" class="pending-banner card" @tap="goPending">
      <text>另有 {{ result.pending_review_count }} 条待人工确认</text>
      <text class="pending-link">去处理 ›</text>
    </view>

    <view v-if="!queried" class="empty card">
      <view class="empty-table-icon" />
      <text class="empty-text">请选择条件后查询</text>
    </view>

    <view v-else-if="!result.rows.length" class="empty card">
      <text class="empty-text">暂无统计数据，可切换日期或下拉同步</text>
    </view>

    <view v-else class="result">
      <view class="table">
        <view class="table-head row">
          <text class="cell product">商品名称</text>
          <text class="cell spec">规格</text>
          <text class="cell num">数量</text>
          <text class="cell num">人数</text>
        </view>
        <view v-for="(row, i) in result.rows" :key="`${row.product}-${row.spec}-${row.unit}-${i}`" class="table-row row" @tap="goOrders(row.product)">
          <text class="cell product wrap">{{ row.product }}</text>
          <text class="cell spec wrap">{{ row.spec || '—' }}</text>
          <text class="cell num qty-cell">{{ formatQuantity(row.quantity, row.unit) }}</text>
          <text class="cell num">{{ row.buyer_count }}</text>
        </view>
      </view>
    </view>
    </view>

    <view v-if="queried && result.rows.length" class="footer">
      <view class="footer-actions">
        <button class="btn-outline" @tap="goOrders()">查看明细</button>
        <button class="btn-danger" @tap="goExport">导出 Excel</button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { fetchStatsSummary, fetchSubscriptions } from '@/api/subscription'
import { reparseStats } from '@/api/stats'
import { toastApiError } from '@/utils/api-helpers'
import { formatQuantity } from '@/utils/format-quantity'
import { chatDisplayName, sortSubscriptionsForFilter } from '@/utils/chat-display'
import { connectReparseProgress } from '@/utils/reparse-ws'
import { useStatsFilterStore } from '@/stores/stats-filter'
import type { DatePreset, StatsSummary, Subscription } from '@/types/business'

const statsFilter = useStatsFilterStore()

const subscriptions = ref<Subscription[]>([])
const sortedSubscriptions = computed(() => sortSubscriptionsForFilter(subscriptions.value))
const selectedIds = ref<string[]>([])
const preset = ref<DatePreset>('today')
const from = ref(statsFilter.from)
const to = ref(statsFilter.to)
const loading = ref(false)
const resetting = ref(false)
const loadingText = ref('查询中…')
const queried = ref(false)
const result = ref<StatsSummary>({ rows: [], total_amount: 0, pending_review_count: 0 })
const parseProgress = ref({ total: 0, done: 0, status: '' as '' | 'running' | 'done' | 'error' })
let closeReparseWs: (() => void) | null = null
let reparseWatchActive = false

const isParsing = computed(() => parseProgress.value.status === 'running')
const queryBtnText = computed(() =>
  isParsing.value
    ? `统计进度 ${parseProgress.value.done}/${parseProgress.value.total}`
    : '查询统计',
)

const presetTabs = [
  { key: 'today' as DatePreset, label: '今天' },
  { key: 'yesterday' as DatePreset, label: '昨天' },
  { key: 'week' as DatePreset, label: '近7天' },
  { key: 'custom' as DatePreset, label: '自定义' },
]

onShow(async () => {
  try {
    subscriptions.value = await fetchSubscriptions()
    syncFromStore()
    if (selectedIds.value.length) {
      await runQuery({ silent: true, sync: false })
    }
  } catch (e) {
    toastApiError(e, '加载失败')
  }
})

onPullDownRefresh(async () => {
  try {
    subscriptions.value = await fetchSubscriptions(true)
    syncFromStore()
    if (selectedIds.value.length) {
      await runQuery({ silent: true, sync: true })
    }
  } catch (e) {
    toastApiError(e, '刷新失败')
  } finally {
    uni.stopPullDownRefresh()
  }
})

function syncFromStore() {
  selectedIds.value = [...statsFilter.chatIds]
  if (!selectedIds.value.length && subscriptions.value.length) {
    selectedIds.value = subscriptions.value.map((s) => s.chat_id)
    statsFilter.setChatIds([...selectedIds.value])
  }
  preset.value = statsFilter.preset
  from.value = statsFilter.from
  to.value = statsFilter.to
}

function toggleChat(chatId: string) {
  const idx = selectedIds.value.indexOf(chatId)
  if (idx >= 0) selectedIds.value.splice(idx, 1)
  else selectedIds.value.push(chatId)
  statsFilter.setChatIds([...selectedIds.value])
}

function removeChat(chatId: string) {
  selectedIds.value = selectedIds.value.filter((id) => id !== chatId)
  statsFilter.setChatIds([...selectedIds.value])
}

function setPreset(key: DatePreset) {
  preset.value = key
  statsFilter.setPreset(key)
  from.value = statsFilter.from
  to.value = statsFilter.to
}

function pickCustomRange() {
  uni.showToast({ title: '自定义日期开发中', icon: 'none' })
  preset.value = 'custom'
}

async function runQuery(options?: { silent?: boolean; sync?: boolean }) {
  const doSync = options?.sync !== false
  if (!options?.silent) loading.value = true
  loadingText.value = doSync ? '同步并查询…' : '查询中…'
  try {
    statsFilter.setChatIds([...selectedIds.value])
    statsFilter.setRange(from.value, to.value)
    const data = await fetchStatsSummary({
      chat_ids: selectedIds.value,
      from: from.value,
      to: to.value,
      sync: doSync,
    })
    result.value = data
    queried.value = true
    const sync = data.sync
    if (sync?.messages_inserted) {
      uni.showToast({
        title: `已同步 ${sync.messages_inserted} 条新消息`,
        icon: 'none',
      })
    } else if (sync?.skipped_recent) {
      uni.showToast({ title: '消息已是最新', icon: 'none', duration: 1500 })
    }
    if (sync?.pending_remaining) {
      uni.showToast({
        title: `还有 ${sync.pending_remaining} 条待解读`,
        icon: 'none',
      })
    }
    updateParseProgress()
  } catch (e) {
    toastApiError(e, '查询失败')
  } finally {
    if (!options?.silent) loading.value = false
    loadingText.value = '查询中…'
  }
}

function updateParseProgress() {
  if (parseProgress.value.status !== 'running') return
  const remaining =
    result.value.parse_pending_in_range ?? result.value.parse_pending_count ?? 0
  const done = Math.max(0, parseProgress.value.total - remaining)
  parseProgress.value = { ...parseProgress.value, done }
}

function finishParseProgress() {
  reparseWatchActive = false
  closeReparseWs?.()
  closeReparseWs = null
  parseProgress.value = { total: 0, done: 0, status: '' }
}

async function onReparseFinished() {
  if (!reparseWatchActive) return
  finishParseProgress()
  uni.showToast({ title: '解析完成', icon: 'success' })
  await runQuery({ silent: true, sync: false })
}

function applyReparseMsg(msg: { total: number; done: number; status: string }) {
  parseProgress.value = {
    total: msg.total,
    done: msg.done,
    status: msg.status as typeof parseProgress.value.status,
  }
  if (msg.status === 'done' || msg.status === 'error') {
    void onReparseFinished()
  }
}

function beginReparseWatch(total: number) {
  finishParseProgress()
  reparseWatchActive = true
  parseProgress.value = { total, done: 0, status: 'running' }
  closeReparseWs = connectReparseProgress({ onProgress: applyReparseMsg })
  void pollAfterReparse()
}

async function pollAfterReparse() {
  updateParseProgress()
  for (let i = 0; i < 120; i++) {
    if (!reparseWatchActive) return
    const pending = result.value.parse_pending_in_range ?? result.value.parse_pending_count ?? 0
    if (pending === 0 && parseProgress.value.total > 0) {
      parseProgress.value = {
        ...parseProgress.value,
        done: parseProgress.value.total,
        status: 'done',
      }
      await onReparseFinished()
      return
    }
    if (parseProgress.value.done >= parseProgress.value.total && parseProgress.value.total > 0) {
      await onReparseFinished()
      return
    }
    await new Promise((r) => setTimeout(r, 2_000))
    if (!reparseWatchActive) return
    await runQuery({ silent: true, sync: false })
    updateParseProgress()
    const pending2 = result.value.parse_pending_in_range ?? result.value.parse_pending_count ?? 0
    if (pending2 === 0 && parseProgress.value.total > 0) {
      parseProgress.value = {
        ...parseProgress.value,
        done: parseProgress.value.total,
        status: 'done',
      }
      await onReparseFinished()
      return
    }
    if (parseProgress.value.done >= parseProgress.value.total) {
      await onReparseFinished()
      return
    }
  }
  finishParseProgress()
  uni.showToast({ title: '仍在后台解析，可稍后再查', icon: 'none' })
}

onBeforeUnmount(() => {
  closeReparseWs?.()
  closeReparseWs = null
})

function handleReset() {
  if (!selectedIds.value.length) {
    uni.showToast({ title: '请先选择群聊', icon: 'none' })
    return
  }
  uni.showModal({
    title: '重新解析',
    content: `将清除 ${from.value} 至 ${to.value} 范围内已有订单，并按最新规则重新解析。是否继续？`,
    confirmColor: '#D81E1E',
    success: async (res) => {
      if (!res.confirm) return
      resetting.value = true
      try {
        statsFilter.setChatIds([...selectedIds.value])
        statsFilter.setRange(from.value, to.value)
        const out = await reparseStats({
          chat_ids: selectedIds.value,
          from: from.value,
          to: to.value,
        })
        if (out.background) {
          uni.showToast({
            title: `已排队 ${out.messages_queued} 条，后台解析中`,
            icon: 'none',
            duration: 2800,
          })
          await runQuery({ silent: true, sync: false })
          beginReparseWatch(out.messages_queued)
        } else {
          finishParseProgress()
          uni.showToast({
            title: `已重跑 ${out.parsed} 条，新增 ${out.order_lines} 单`,
            icon: 'none',
            duration: 2500,
          })
          await runQuery({ silent: true, sync: false })
        }
      } catch (e) {
        toastApiError(e, '重置失败')
      } finally {
        resetting.value = false
      }
    },
  })
}

function goPending() {
  uni.navigateTo({ url: '/pages/stats/pending' })
}

function goOrders(product?: string) {
  if (!queried.value || !result.value.rows.length) {
    uni.showToast({ title: '请先查询统计', icon: 'none' })
    return
  }
  statsFilter.setChatIds([...selectedIds.value])
  statsFilter.setRange(from.value, to.value)
  if (product) {
    statsFilter.setProduct(product)
  } else {
    statsFilter.clearProduct()
  }
  const query = product ? `?product=${encodeURIComponent(product)}` : ''
  uni.navigateTo({ url: `/pages/stats/orders${query}` })
}

function goAddSubscription() {
  uni.switchTab({ url: '/pages/subscription/list' })
}

function goExport() {
  if (!queried.value || !result.value.rows.length) {
    uni.showToast({ title: '请先查询统计', icon: 'none' })
    return
  }
  statsFilter.setChatIds([...selectedIds.value])
  statsFilter.setRange(from.value, to.value)
  uni.navigateTo({ url: '/pages/stats/export' })
}
</script>

<style lang="scss" scoped>

.page-root {
  min-height: 100vh;
  background: $color-bg;
}

.page-body {
  padding: 24rpx;
  /* Tab 页：底栏高度 72+24，TabBar 自己处理 Home 条，勿再加 safe-area */
  padding-bottom: 108rpx;
  box-sizing: border-box;
}

.filter {
  padding: 28rpx;
}

.label {
  display: block;
  font-size: 26rpx;
  color: $color-text-secondary;
  margin-bottom: 16rpx;
}

.chips-scroll {
  width: 100%;
  white-space: nowrap;
}

.chips {
  display: inline-flex;
  gap: 16rpx;
  padding-bottom: 8rpx;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 8rpx;
  padding: 12rpx 20rpx;
  border-radius: 999rpx;
  border: 1rpx solid $color-border;
  background: #fff;
  font-size: 24rpx;
  color: $color-text;

  &.active {
    background: $color-primary;
    border-color: $color-primary;
    color: #fff;
  }

  &.chip-add {
    width: 64rpx;
    justify-content: center;
    color: $color-primary;
    font-size: 32rpx;
    font-weight: 300;
  }
}

.chip-close {
  font-size: 28rpx;
  line-height: 1;
  opacity: 0.9;
}

.preset-tabs {
  display: flex;
  gap: 32rpx;
  margin-top: 28rpx;
  border-bottom: 1rpx solid $color-border;
}

.preset-tab {
  padding-bottom: 16rpx;
  font-size: 28rpx;
  color: $color-text-secondary;
  position: relative;

  &.active {
    color: $color-primary;
    font-weight: 600;

    &::after {
      content: '';
      position: absolute;
      left: 0;
      right: 0;
      bottom: 0;
      height: 4rpx;
      background: $color-primary;
      border-radius: 2rpx;
    }
  }
}

.date-range {
  margin-top: 20rpx;
  font-size: 26rpx;
  color: $color-text;
  display: flex;
  justify-content: space-between;
}

.date-edit {
  color: $color-primary;
}

.query-actions {
  margin-top: 28rpx;
  display: flex;
  gap: 16rpx;
  align-items: stretch;
}

.query-btn {
  flex: 1;
  margin-top: 0;
  width: auto;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;

  &--progress {
    font-size: 26rpx;
  }

  &[disabled] {
    opacity: 0.65;
  }
}

.reset-btn {
  flex-shrink: 0;
  width: 136rpx;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 26rpx;
  margin: 0;
  padding: 0;
  background: #fff;
  color: $color-text-secondary;
  border: 1rpx solid $color-border;
  border-radius: $radius-button;

  &::after {
    border: none;
  }

  &[disabled] {
    opacity: 0.5;
  }
}

.empty {
  margin-top: 24rpx;
  padding: 80rpx 48rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.empty-table-icon {
  width: 120rpx;
  height: 80rpx;
  border: 2rpx solid $color-border;
  border-radius: 8rpx;
  margin-bottom: 24rpx;
  position: relative;

  &::before,
  &::after {
    content: '';
    position: absolute;
    left: 16rpx;
    right: 16rpx;
    height: 1rpx;
    background: $color-border;
  }
  &::before { top: 28rpx; }
  &::after { top: 48rpx; }
}

.empty-text {
  font-size: 26rpx;
  color: $color-text-secondary;
}

.pending-banner {
  margin-top: 20rpx;
  padding: 24rpx 28rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 26rpx;
  color: $color-danger;
  background: #fff8f8;
  border: 1rpx solid rgba($color-danger, 0.2);

  &:active {
    opacity: 0.85;
  }
}

.pending-link {
  color: $color-primary;
  flex-shrink: 0;
}

.result {
  margin-top: 24rpx;
}

.table {
  width: 100%;
  background: #fff;
  border-radius: $radius-card;
  border: 1rpx solid $color-border;
  overflow: hidden;
}

.row {
  display: flex;
  align-items: flex-start;
}

.table-head {
  background: $color-page;
  font-weight: 600;
  font-size: 24rpx;
  color: $color-text;
}

.table-row {
  font-size: 24rpx;
  color: $color-text;
  border-top: 1rpx solid $color-border;

  &:active {
    background: $color-primary-light;
  }
}

.table-head .cell {
  padding-top: 16rpx;
  padding-bottom: 16rpx;
}

.cell {
  flex: 1;
  padding: 16rpx 12rpx;
  min-width: 100rpx;
  white-space: nowrap;
  box-sizing: border-box;

  &.wrap {
    white-space: normal;
    word-wrap: break-word;
    word-break: break-all;
    line-height: 1.45;
  }

  &.product {
    flex: 2;
    min-width: 0;
  }

  &.spec {
    flex: 1.2;
    min-width: 0;
  }

  &.num {
    text-align: right;
    min-width: 120rpx;
    flex: 0.75;
    padding-top: 18rpx;
  }

  &.qty-cell {
    white-space: nowrap;
  }
}

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 100;
  background: #fff;
  border-top: 1rpx solid $color-border;
  padding: 12rpx 24rpx;
  box-shadow: 0 -4rpx 20rpx rgba(0, 0, 0, 0.05);
}

.footer-actions {
  display: flex;
  gap: 16rpx;
}

.btn-outline,
.btn-danger {
  flex: 1;
  height: 72rpx;
  line-height: 72rpx;
  font-size: 28rpx;
  border-radius: $radius-button;
  border: none;
  padding: 0;
  margin: 0;

  &::after {
    border: none;
  }
}

.btn-outline {
  background: #fff;
  color: $color-primary;
  border: 2rpx solid $color-primary;
}

.btn-danger {
  background: $color-danger;
  color: #fff;
}
</style>
