<template>
  <view class="page">
    <view class="filter card">
      <text class="label">选择群聊</text>
      <scroll-view scroll-x class="chips-scroll" :show-scrollbar="false">
        <view class="chips">
          <view
            v-for="sub in subscriptions"
            :key="sub.chat_id"
            class="chip"
            :class="{ active: selectedIds.includes(sub.chat_id) }"
            @tap="toggleChat(sub.chat_id)"
          >
            <text class="chip-text">{{ shortName(sub.name) }}</text>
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

      <button class="query-btn btn-primary" :loading="loading" @tap="runQuery">
        查询统计
      </button>
    </view>

    <view v-if="!queried" class="empty card">
      <view class="empty-table-icon" />
      <text class="empty-text">请选择条件后查询</text>
    </view>

    <view v-else-if="!result.rows.length" class="empty card">
      <text class="empty-text">暂无统计数据</text>
    </view>

    <view v-else class="result">
      <scroll-view scroll-x class="table-scroll">
        <view class="table">
          <view class="table-head row">
            <text class="cell name">群名</text>
            <text class="cell">商品</text>
            <text class="cell">规格</text>
            <text class="cell num">单价</text>
            <text class="cell num">数量</text>
            <text class="cell num">人数</text>
            <text class="cell num amount">金额</text>
          </view>
          <view v-for="(row, i) in result.rows" :key="i" class="table-row row" @tap="goOrders(row.product)">
            <text class="cell name">{{ row.chat_name }}</text>
            <text class="cell">{{ row.product }}</text>
            <text class="cell">{{ row.spec }}</text>
            <text class="cell num">{{ row.unit_price }}</text>
            <text class="cell num">{{ row.quantity }}</text>
            <text class="cell num">{{ row.buyer_count }}</text>
            <text class="cell num amount">¥{{ row.amount }}</text>
          </view>
        </view>
      </scroll-view>
    </view>

    <view v-if="queried && result.rows.length" class="footer safe-bottom">
      <view class="total">
        <text class="total-label">合计</text>
        <text class="total-amount">¥{{ result.total_amount.toFixed(1) }}</text>
      </view>
      <view class="footer-actions">
        <button class="btn-outline" @tap="goOrders()">查看明细</button>
        <button class="btn-danger" @tap="goExport">导出 Excel</button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { fetchStatsSummary, fetchSubscriptions } from '@/api/subscription'
import { useStatsFilterStore } from '@/stores/stats-filter'
import type { DatePreset, StatsSummary, Subscription } from '@/types/business'

const statsFilter = useStatsFilterStore()

const subscriptions = ref<Subscription[]>([])
const selectedIds = ref<string[]>([])
const preset = ref<DatePreset>('today')
const from = ref(statsFilter.from)
const to = ref(statsFilter.to)
const loading = ref(false)
const queried = ref(false)
const result = ref<StatsSummary>({ rows: [], total_amount: 0 })

const presetTabs = [
  { key: 'today' as DatePreset, label: '今天' },
  { key: 'yesterday' as DatePreset, label: '昨天' },
  { key: 'week' as DatePreset, label: '近7天' },
  { key: 'custom' as DatePreset, label: '自定义' },
]

onShow(async () => {
  subscriptions.value = await fetchSubscriptions()
  syncFromStore()
  if (statsFilter.chatIds.length) {
    await runQuery()
  }
})

function syncFromStore() {
  selectedIds.value = [...statsFilter.chatIds]
  preset.value = statsFilter.preset
  from.value = statsFilter.from
  to.value = statsFilter.to
}

function shortName(name: string) {
  const plain = name.replace(/[^\u4e00-\u9fa5a-zA-Z0-9]/g, '')
  return plain.length > 8 ? `${plain.slice(0, 8)}…` : plain || name.slice(0, 8)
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

async function runQuery() {
  loading.value = true
  try {
    statsFilter.setChatIds([...selectedIds.value])
    statsFilter.setRange(from.value, to.value)
    result.value = await fetchStatsSummary({
      chat_ids: selectedIds.value,
      from: from.value,
      to: to.value,
    })
    queried.value = true
  } finally {
    loading.value = false
  }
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
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 200rpx;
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

.query-btn {
  margin-top: 28rpx;
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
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

.result {
  margin-top: 24rpx;
}

.table-scroll {
  width: 100%;
}

.table {
  min-width: 100%;
  background: #fff;
  border-radius: $radius-card;
  border: 1rpx solid $color-border;
  overflow: hidden;
}

.row {
  display: flex;
  align-items: center;
  min-width: 920rpx;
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

.cell {
  flex: 1;
  padding: 20rpx 12rpx;
  min-width: 100rpx;
  white-space: nowrap;

  &.name {
    min-width: 160rpx;
    flex: 1.2;
  }

  &.num {
    text-align: right;
    min-width: 80rpx;
  }

  &.amount {
    color: $color-danger;
    font-weight: 600;
    min-width: 120rpx;
  }
}

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  background: #fff;
  border-top: 1rpx solid $color-border;
  padding: 20rpx 24rpx;
  padding-bottom: calc(20rpx + env(safe-area-inset-bottom));
  box-shadow: 0 -4rpx 24rpx rgba(0, 0, 0, 0.04);
}

.total {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 16rpx;
}

.total-label {
  font-size: 28rpx;
  color: $color-text;
}

.total-amount {
  font-size: 40rpx;
  font-weight: 700;
  color: $color-danger;
}

.footer-actions {
  display: flex;
  gap: 16rpx;
}

.btn-outline,
.btn-danger {
  flex: 1;
  height: 80rpx;
  line-height: 80rpx;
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
