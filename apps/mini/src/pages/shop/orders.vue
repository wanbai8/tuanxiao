<template>
  <view class="page">
    <view class="search card">
      <input v-model="phone" class="input" type="number" placeholder="输入下单手机号查询" maxlength="11" />
      <button class="btn-primary search-btn" size="mini" @tap="load">查询</button>
    </view>

    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">查询中…</text>
    </view>

    <view v-else-if="!orders.length && searched" class="empty card">
      <text class="text-secondary">暂无订单记录</text>
    </view>

    <view v-for="item in orders" :key="item.id" class="order-card card">
      <view class="order-top">
        <text class="name">{{ item.product_name }}</text>
        <text class="status">{{ statusLabel(item.payment_status) }}</text>
      </view>
      <text class="meta">{{ item.quantity }}{{ item.unit }} · ¥{{ item.amount_est.toFixed(2) }}</text>
      <text class="time text-secondary">{{ formatTime(item.message_at) }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { type ShopOrderLine, fetchShopOrders } from '@/api/shop'

const sid = ref('')
const phone = ref('')
const orders = ref<ShopOrderLine[]>([])
const loading = ref(false)
const searched = ref(false)

function statusLabel(s: string) {
  if (s === 'paid') return '已支付'
  if (s === 'pending') return '待支付'
  return '已登记'
}

function formatTime(iso: string) {
  return iso.replace('T', ' ').slice(0, 16)
}

async function load() {
  if (!/^1\d{10}$/.test(phone.value.trim())) {
    uni.showToast({ title: '请输入有效手机号', icon: 'none' })
    return
  }
  loading.value = true
  searched.value = true
  try {
    orders.value = await fetchShopOrders(sid.value, phone.value.trim())
  } catch (e) {
    uni.showToast({ title: (e as Error).message || '查询失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

onLoad((opts) => {
  sid.value = String(opts?.sid || '')
  phone.value = String(opts?.phone || '')
  if (phone.value) void load()
})
</script>

<style lang="scss" scoped>
@use '@/styles/tokens.scss' as *;

.page {
  padding: 24rpx;
}

.search {
  display: flex;
  gap: 16rpx;
  padding: 20rpx;
  margin-bottom: 24rpx;
  .input {
    flex: 1;
    padding: 16rpx;
    border: 1rpx solid $color-border;
    border-radius: 12rpx;
  }
}

.order-card {
  padding: 24rpx;
  margin-bottom: 20rpx;
}

.order-top {
  display: flex;
  justify-content: space-between;
  .name {
    font-weight: 600;
  }
  .status {
    font-size: 24rpx;
    color: $color-primary;
  }
}

.meta {
  display: block;
  margin-top: 12rpx;
}

.time {
  font-size: 24rpx;
  margin-top: 8rpx;
  display: block;
}

.empty,
.loading-wrap {
  padding: 80rpx;
  text-align: center;
}
</style>
