<template>
  <view class="page">
    <view v-if="rawText" class="quote card">
      <text class="quote-label">聊天原文</text>
      <text class="quote-text">{{ rawText }}</text>
    </view>

    <view class="form card">
      <view class="field">
        <text class="label required">所属群聊</text>
        <picker :range="chatNames" :value="chatIndex" @change="onChatChange">
          <view class="picker-value">{{ chatNames[chatIndex] || '请选择' }} ▼</view>
        </picker>
      </view>
      <view class="field">
        <text class="label required">团员昵称</text>
        <input v-model="form.buyer_nickname" class="input" placeholder="请输入昵称" />
      </view>

      <view v-for="(item, idx) in items" :key="item.key" class="product-block">
        <view class="product-head">
          <text class="product-title">商品 {{ idx + 1 }}</text>
          <text v-if="items.length > 1" class="remove-link" @tap="removeItem(idx)">移除</text>
        </view>
        <view class="field">
          <text class="label required">商品</text>
          <input v-model="item.product_name" class="input" placeholder="请输入商品名称" />
        </view>
        <view class="field row-field">
          <view class="qty-field">
            <text class="label required">数量</text>
            <view class="stepper">
              <text class="step-btn" @tap="changeQty(idx, -1)">−</text>
              <input v-model.number="item.quantity" class="qty-input" type="digit" />
              <text class="step-btn" @tap="changeQty(idx, 1)">+</text>
            </view>
          </view>
          <view class="unit-field">
            <text class="label">单位</text>
            <input v-model="item.unit" class="input" placeholder="盒" />
          </view>
        </view>
      </view>

      <view class="add-row" @tap="addItem">
        <text class="add-text">+ 添加商品</text>
      </view>

      <view class="field">
        <text class="label">备注</text>
        <input v-model="form.remark" class="input" placeholder="可选" />
      </view>
    </view>

    <view class="actions safe-bottom">
      <button class="save-btn btn-primary" :loading="saving" @tap="handleSave">保存</button>
      <text v-if="isEdit" class="delete-link" @tap="handleDelete">删除此条</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { fetchSubscriptions } from '@/api/subscription'
import {
  deleteOrderLine,
  getOrderLine,
  saveOrderLine,
} from '@/api/stats'
import { useStatsFilterStore } from '@/stores/stats-filter'
import type { Subscription } from '@/types/business'

interface ProductRow {
  key: string
  id?: string
  product_name: string
  quantity: number
  unit: string
}

const statsFilter = useStatsFilterStore()
const primaryId = ref('')
const isEdit = computed(() => !!primaryId.value)
const saving = ref(false)
const subscriptions = ref<Subscription[]>([])
const rawText = ref('')
const removedIds = ref<string[]>([])

const form = reactive({
  chat_id: '',
  buyer_nickname: '',
  remark: '',
})

const items = ref<ProductRow[]>([newRow()])

const chatNames = computed(() => subscriptions.value.map((s) => s.name))
const chatIndex = computed(() =>
  Math.max(
    0,
    subscriptions.value.findIndex((s) => s.chat_id === form.chat_id),
  ),
)

function newRow(seed?: Partial<ProductRow>): ProductRow {
  return {
    key: `row-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    id: seed?.id,
    product_name: seed?.product_name || '',
    quantity: seed?.quantity ?? 1,
    unit: seed?.unit || '盒',
  }
}

onLoad(async (query) => {
  subscriptions.value = await fetchSubscriptions()
  primaryId.value = String(query?.id || '')

  if (primaryId.value) {
    uni.setNavigationBarTitle({ title: '编辑订单' })
    const bundle = await getOrderLine(primaryId.value)
    if (bundle?.items.length) {
      const first = bundle.items[0]
      form.chat_id = first.chat_id
      form.buyer_nickname = first.buyer_nickname
      rawText.value = bundle.raw_text || first.raw_text || ''
      form.remark = first.is_manual ? first.raw_text : ''
      items.value = bundle.items.map((line) =>
        newRow({
          id: line.id,
          product_name: line.product_name,
          quantity: line.quantity,
          unit: line.unit,
        }),
      )
    }
  } else {
    uni.setNavigationBarTitle({ title: '补录订单' })
    form.chat_id = statsFilter.chatIds[0] || subscriptions.value[0]?.chat_id || ''
  }
})

function onChatChange(e: { detail: { value: number } }) {
  const sub = subscriptions.value[e.detail.value]
  if (sub) form.chat_id = sub.chat_id
}

function addItem() {
  items.value.push(newRow())
}

function removeItem(idx: number) {
  const row = items.value[idx]
  if (row?.id) removedIds.value.push(row.id)
  items.value.splice(idx, 1)
  if (!items.value.length) items.value.push(newRow())
}

function changeQty(idx: number, delta: number) {
  const row = items.value[idx]
  if (!row) return
  row.quantity = Math.max(0.1, (row.quantity || 1) + delta)
}

async function handleSave() {
  const rows = items.value.filter((r) => r.product_name.trim())
  if (!form.chat_id || !form.buyer_nickname.trim() || !rows.length) {
    uni.showToast({ title: '请填写必填项', icon: 'none' })
    return
  }
  saving.value = true
  try {
    for (const id of removedIds.value) {
      await deleteOrderLine(id)
    }
    for (const row of rows) {
      await saveOrderLine(
        {
          chat_id: form.chat_id,
          buyer_nickname: form.buyer_nickname.trim(),
          product_name: row.product_name.trim(),
          quantity: row.quantity,
          unit: row.unit || '份',
          remark: form.remark,
        },
        row.id,
      )
    }
    statsFilter.setStatsStale(true)
    uni.showToast({ title: '已保存', icon: 'success' })
    setTimeout(() => uni.navigateBack(), 500)
  } finally {
    saving.value = false
  }
}

function handleDelete() {
  if (!primaryId.value) return
  uni.showModal({
    title: '删除此条',
    content: items.value.length > 1 ? '将删除本条消息下的全部订单明细，确定？' : '确定删除该订单明细？',
    confirmColor: '#D81E1E',
    success: async (res) => {
      if (!res.confirm) return
      const ids = new Set([
        primaryId.value,
        ...items.value.map((r) => r.id).filter(Boolean) as string[],
      ])
      for (const id of ids) await deleteOrderLine(id)
      statsFilter.setStatsStale(true)
      uni.showToast({ title: '已删除', icon: 'success' })
      setTimeout(() => uni.navigateBack(), 500)
    },
  })
}
</script>

<style lang="scss" scoped>

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 200rpx;
}

.quote {
  padding: 24rpx 28rpx;
  margin-bottom: 24rpx;
}

.quote-label {
  display: block;
  font-size: 22rpx;
  color: $color-text-secondary;
  margin-bottom: 8rpx;
}

.quote-text {
  font-size: 26rpx;
  color: $color-text;
  line-height: 1.5;
}

.form {
  padding: 8rpx 28rpx;
}

.field {
  padding: 24rpx 0;
  border-bottom: 1rpx solid $color-border;

  &:last-child {
    border-bottom: none;
  }
}

.label {
  display: block;
  font-size: 24rpx;
  color: $color-text-secondary;
  margin-bottom: 12rpx;

  &.required::before {
    content: '*';
    color: $color-danger;
    margin-right: 4rpx;
  }
}

.input,
.picker-value {
  font-size: 28rpx;
  color: $color-text;
  width: 100%;
}

.product-block {
  margin: 8rpx 0 16rpx;
  padding: 8rpx 0 16rpx;
  border-bottom: 1rpx dashed $color-border;
}

.product-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8rpx 0 4rpx;
}

.product-title {
  font-size: 26rpx;
  font-weight: 600;
  color: $color-text;
}

.remove-link {
  font-size: 24rpx;
  color: $color-danger;
}

.add-row {
  padding: 20rpx 0;
  text-align: center;
}

.add-text {
  font-size: 28rpx;
  color: $color-primary;
}

.row-field {
  display: flex;
  gap: 24rpx;
}

.qty-field {
  flex: 1;
}

.unit-field {
  width: 160rpx;
}

.stepper {
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.step-btn {
  width: 56rpx;
  height: 56rpx;
  line-height: 56rpx;
  text-align: center;
  background: $color-bg;
  border-radius: 8rpx;
  font-size: 32rpx;
  color: $color-primary;
}

.qty-input {
  width: 80rpx;
  text-align: center;
  font-size: 28rpx;
}

.actions {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 20rpx 24rpx;
  padding-bottom: calc(20rpx + env(safe-area-inset-bottom));
  background: #fff;
  border-top: 1rpx solid $color-border;
}

.save-btn {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
}

.delete-link {
  display: block;
  text-align: center;
  margin-top: 20rpx;
  font-size: 28rpx;
  color: $color-danger;
}
</style>
