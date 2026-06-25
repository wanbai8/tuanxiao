<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  theme: string
  block: Record<string, unknown>
  product: {
    canonical_name: string
    list_price: number
    unit: string
    cover_image: string
    short_desc: string
    detail: string
    images: string[]
  }
}>()

const themeClass = computed(() => `theme-${props.theme || 'warm_grocery'}`)

function imageAt(index: number) {
  const imgs = props.product.images?.length ? props.product.images : [props.product.cover_image]
  return imgs[index] || props.product.cover_image || ''
}
</script>

<template>
  <view class="layout-block" :class="[themeClass, `block-${block.type}`]">
    <template v-if="block.type === 'hero'">
      <image
        v-if="imageAt(Number(block.image_index) || 0)"
        class="hero-img"
        :src="imageAt(Number(block.image_index) || 0)"
        mode="aspectFill"
      />
    </template>

    <template v-else-if="block.type === 'price_tag'">
      <view class="price-tag" :class="{ emphasis: block.emphasis }">
        <text class="price">¥{{ product.list_price }}</text>
        <text class="unit">/ {{ product.unit }}</text>
      </view>
      <text v-if="product.short_desc" class="short-desc">{{ product.short_desc }}</text>
    </template>

    <template v-else-if="block.type === 'bullet_list'">
      <view v-for="(item, idx) in (block.items as string[])" :key="idx" class="bullet">
        <text class="dot">•</text>
        <text class="bullet-text">{{ item }}</text>
      </view>
    </template>

    <template v-else-if="block.type === 'rich_text'">
      <text class="rich-text">{{ block.content || product.detail }}</text>
    </template>

    <template v-else-if="block.type === 'tag_row'">
      <view class="tags">
        <text v-for="(tag, idx) in (block.tags as string[])" :key="idx" class="tag">{{ tag }}</text>
      </view>
    </template>
  </view>
</template>

<style lang="scss" scoped>
@use '@/styles/tokens.scss' as *;

.layout-block {
  margin-bottom: 24rpx;
}

.hero-img {
  width: 100%;
  height: 420rpx;
  border-radius: 16rpx;
}

.price-tag {
  display: flex;
  align-items: baseline;
  gap: 8rpx;
  .price {
    font-size: 44rpx;
    font-weight: 700;
    color: $color-danger;
  }
  .unit {
    font-size: 26rpx;
    color: $color-text-secondary;
  }
}

.short-desc {
  display: block;
  margin-top: 12rpx;
  font-size: 28rpx;
  color: $color-text-secondary;
}

.bullet {
  display: flex;
  gap: 12rpx;
  margin-bottom: 12rpx;
  .dot {
    color: $color-primary;
  }
  .bullet-text {
    flex: 1;
    line-height: 1.5;
  }
}

.rich-text {
  line-height: 1.7;
  white-space: pre-wrap;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 12rpx;
}
.tag {
  padding: 6rpx 16rpx;
  background: #fff8ee;
  color: $color-primary;
  border-radius: 999rpx;
  font-size: 24rpx;
}

.theme-minimal .price {
  color: $color-text;
}
.theme-editorial .rich-text {
  font-size: 30rpx;
  letter-spacing: 0.5rpx;
}
.theme-warm_grocery .hero-img {
  border-radius: 24rpx;
}
</style>
