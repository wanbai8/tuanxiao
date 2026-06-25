<template>
  <view class="page">
    <view class="tip card">
      <text>帮卖说明：修改后的产品将存入您的产品库，分享链接后团员从您的店铺下单。上级改价不影响您已帮卖的产品。</text>
    </view>
    <view class="actions">
      <button class="btn-primary" @tap="goEdit">编辑产品信息</button>
      <button class="btn-outline" @tap="goCatalog">前往产品库发布</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'

const catalogId = ref('')
const name = ref('')

function goEdit() {
  uni.navigateTo({ url: `/pages/catalog/edit?id=${catalogId.value}` })
}

function goCatalog() {
  uni.navigateTo({ url: `/pages/catalog/detail?id=${catalogId.value}` })
}

onLoad((opts) => {
  catalogId.value = String(opts?.catalog_id || '')
  name.value = decodeURIComponent(String(opts?.name || ''))
  if (name.value) uni.setNavigationBarTitle({ title: `帮卖 · ${name.value}` })
})
</script>

<style lang="scss" scoped>
@use '@/styles/tokens.scss' as *;

.page {
  padding: 24rpx;
}

.tip {
  padding: 24rpx;
  font-size: 26rpx;
  line-height: 1.6;
  color: $color-text-secondary;
  margin-bottom: 32rpx;
}

.actions {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.btn-outline {
  background: #fff;
  color: $color-primary;
  border: 2rpx solid $color-primary;
  border-radius: $radius-button;
  &::after {
    border: none;
  }
}
</style>
