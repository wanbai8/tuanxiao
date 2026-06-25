<template>
  <view class="page">
    <view class="section card">
      <text class="section-title">商品清单</text>
      <view v-for="(line, idx) in cart" :key="idx" class="line">
        <text class="line-name">{{ line.name }}</text>
        <text class="line-qty">{{ line.quantity }}{{ line.unit }}</text>
        <text class="line-amt">¥{{ (line.quantity * line.unit_price).toFixed(2) }}</text>
      </view>
      <view class="total-row">
        <text>合计</text>
        <text class="total">¥{{ total.toFixed(2) }}</text>
      </view>
    </view>

    <view class="section card form">
      <text class="section-title">联系信息</text>
      <view class="field">
        <text class="label">昵称</text>
        <input v-model="nickname" class="input" placeholder="怎么称呼您" maxlength="32" />
      </view>
      <view class="field">
        <text class="label">手机号</text>
        <input v-model="phone" class="input" type="number" placeholder="方便取货联系" maxlength="11" />
      </view>
      <view class="field">
        <text class="label">备注</text>
        <textarea v-model="remark" class="textarea" placeholder="口味、取货时间等（选填）" />
      </view>
      <text class="hint text-secondary">请填写真实手机号，方便团长通知取货</text>
    </view>

    <view class="safe-bottom">
      <button class="btn-primary submit-btn" :loading="submitting" @tap="submit">确认下单</button>
      <button class="link-btn" @tap="goOrders">查询我的订单</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { getWxLoginCode } from '@/api/auth'
import {
  type CartLine,
  clearCart,
  createShopOrders,
  loadCart,
  shopPrepay,
} from '@/api/shop'

const sid = ref('')
const cart = ref<CartLine[]>([])
const nickname = ref('')
const phone = ref('')
const remark = ref('')
const submitting = ref(false)

const total = computed(() => cart.value.reduce((s, l) => s + l.quantity * l.unit_price, 0))

function goOrders() {
  uni.navigateTo({ url: `/pages/shop/orders?sid=${encodeURIComponent(sid.value)}` })
}

async function submit() {
  if (!nickname.value.trim() || !/^1\d{10}$/.test(phone.value.trim())) {
    uni.showToast({ title: '请填写昵称和有效手机号', icon: 'none' })
    return
  }
  if (!cart.value.length) {
    uni.showToast({ title: '购物车为空', icon: 'none' })
    return
  }
  submitting.value = true
  try {
    const res = await createShopOrders(sid.value, {
      buyer_nickname: nickname.value.trim(),
      buyer_phone: phone.value.trim(),
      remark: remark.value.trim(),
      items: cart.value.map((l) => ({
        listing_id: l.listing_id,
        quantity: l.quantity,
        variant_id: l.variant_id,
      })),
    })
    if (res.payment_required) {
      const code = await getWxLoginCode()
      await shopPrepay(
        sid.value,
        res.orders.map((o) => o.id),
        code,
      )
      uni.showToast({ title: '支付功能配置中', icon: 'none' })
    } else {
      uni.showToast({ title: '下单成功', icon: 'success' })
    }
    clearCart(sid.value)
    setTimeout(() => {
      uni.redirectTo({ url: `/pages/shop/orders?sid=${encodeURIComponent(sid.value)}&phone=${phone.value.trim()}` })
    }, 600)
  } catch (e) {
    uni.showToast({ title: (e as Error).message || '下单失败', icon: 'none' })
  } finally {
    submitting.value = false
  }
}

onLoad((opts) => {
  sid.value = String(opts?.sid || '')
  cart.value = loadCart(sid.value)
  if (!cart.value.length) {
    uni.showToast({ title: '请先选择商品', icon: 'none' })
    setTimeout(() => uni.navigateBack(), 500)
  }
})
</script>

<style lang="scss" scoped>
@use '@/styles/tokens.scss' as *;

.page {
  padding: 24rpx;
}

.section {
  padding: 24rpx;
  margin-bottom: 24rpx;
}

.line {
  display: flex;
  align-items: center;
  padding: 16rpx 0;
  border-bottom: 1rpx solid $color-border;
  .line-name {
    flex: 1;
  }
  .line-qty {
    margin-right: 16rpx;
    color: $color-text-secondary;
  }
}

.total-row {
  display: flex;
  justify-content: space-between;
  padding-top: 20rpx;
  font-weight: 600;
  .total {
    color: $color-danger;
  }
}

.field {
  margin-bottom: 24rpx;
}

.label {
  display: block;
  font-size: 26rpx;
  color: $color-text-secondary;
  margin-bottom: 12rpx;
}

.input,
.textarea {
  width: 100%;
  padding: 20rpx;
  border: 1rpx solid $color-border;
  border-radius: 12rpx;
  box-sizing: border-box;
}

.textarea {
  min-height: 120rpx;
}

.hint {
  font-size: 24rpx;
}

.submit-btn {
  width: 100%;
  margin-top: 16rpx;
}

.link-btn {
  margin-top: 20rpx;
  background: transparent;
  color: $color-primary;
  font-size: 28rpx;
  &::after {
    border: none;
  }
}
</style>
