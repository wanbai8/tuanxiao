<template>
  <view class="page">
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
      <view class="field">
        <text class="label required">商品</text>
        <picker :range="products" :value="productIndex" @change="onProductChange">
          <view class="picker-value">{{ form.product_name || '请选择' }} ▼</view>
        </picker>
      </view>
      <view class="field row-field">
        <view class="qty-field">
          <text class="label required">数量</text>
          <view class="stepper">
            <text class="step-btn" @tap="changeQty(-1)">−</text>
            <input v-model.number="form.quantity" class="qty-input" type="number" />
            <text class="step-btn" @tap="changeQty(1)">+</text>
          </view>
        </view>
        <view class="unit-field">
          <text class="label">单位</text>
          <input v-model="form.unit" class="input" placeholder="盒" />
        </view>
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
  PRODUCT_OPTIONS,
  saveOrderLine,
} from '@/api/stats'
import { useStatsFilterStore } from '@/stores/stats-filter'
import type { Subscription } from '@/types/business'

const statsFilter = useStatsFilterStore()
const orderId = ref('')
const isEdit = computed(() => !!orderId.value)
const saving = ref(false)
const subscriptions = ref<Subscription[]>([])
const products = PRODUCT_OPTIONS

const form = reactive({
  chat_id: '',
  buyer_nickname: '',
  product_name: products[0],
  quantity: 1,
  unit: '盒',
  remark: '',
})

const chatNames = computed(() => subscriptions.value.map((s) => s.name))
const chatIndex = computed(() =>
  Math.max(
    0,
    subscriptions.value.findIndex((s) => s.chat_id === form.chat_id),
  ),
)
const productIndex = computed(() =>
  Math.max(0, products.indexOf(form.product_name)),
)

onLoad(async (query) => {
  subscriptions.value = await fetchSubscriptions()
  orderId.value = String(query?.id || '')
  const mode = String(query?.mode || '')

  if (orderId.value) {
    uni.setNavigationBarTitle({ title: '编辑订单' })
    const line = await getOrderLine(orderId.value)
    if (line) {
      form.chat_id = line.chat_id
      form.buyer_nickname = line.buyer_nickname
      form.product_name = line.product_name
      form.quantity = line.quantity
      form.unit = line.unit
      form.remark = line.is_manual ? line.raw_text : ''
    }
  } else {
    uni.setNavigationBarTitle({ title: mode === 'create' ? '补录订单' : '补录订单' })
    form.chat_id = statsFilter.chatIds[0] || subscriptions.value[0]?.chat_id || ''
  }
})

function onChatChange(e: { detail: { value: number } }) {
  const sub = subscriptions.value[e.detail.value]
  if (sub) form.chat_id = sub.chat_id
}

function onProductChange(e: { detail: { value: number } }) {
  form.product_name = products[e.detail.value]
}

function changeQty(delta: number) {
  form.quantity = Math.max(1, (form.quantity || 1) + delta)
}

async function handleSave() {
  if (!form.chat_id || !form.buyer_nickname.trim() || !form.product_name) {
    uni.showToast({ title: '请填写必填项', icon: 'none' })
    return
  }
  saving.value = true
  try {
    await saveOrderLine(
      {
        chat_id: form.chat_id,
        buyer_nickname: form.buyer_nickname.trim(),
        product_name: form.product_name,
        quantity: form.quantity,
        unit: form.unit || '份',
        remark: form.remark,
      },
      orderId.value || undefined,
    )
    statsFilter.setStatsStale(true)
    uni.showToast({ title: '已保存', icon: 'success' })
    setTimeout(() => uni.navigateBack(), 500)
  } finally {
    saving.value = false
  }
}

function handleDelete() {
  if (!orderId.value) return
  uni.showModal({
    title: '删除此条',
    content: '确定删除该订单明细？',
    confirmColor: '#D81E1E',
    success: async (res) => {
      if (!res.confirm) return
      await deleteOrderLine(orderId.value)
      statsFilter.setStatsStale(true)
      uni.showToast({ title: '已删除', icon: 'success' })
      setTimeout(() => uni.navigateBack(), 500)
    },
  })
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 200rpx;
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
