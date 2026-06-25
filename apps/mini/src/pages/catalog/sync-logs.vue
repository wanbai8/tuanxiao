<template>
  <view class="page">
    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="logs.length" class="log-list">
      <view v-for="item in logs" :key="item.id" class="log-card card">
        <view class="log-top">
          <text class="log-action" :class="item.action">{{ actionLabel(item.action) }}</text>
          <text class="log-time">{{ formatDateTime(item.created_at) }}</text>
        </view>
        <text v-if="item.catalog_name" class="log-product">{{ item.catalog_name }}</text>
        <text v-if="item.changed_fields.length" class="log-fields">
          变更：{{ item.changed_fields.join('、') }}
        </text>
        <text v-if="item.error" class="log-error">{{ item.error }}</text>
      </view>
    </view>

    <view v-else class="empty card">
      <text class="text-secondary">暂无同步记录</text>
    </view>

    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { fetchCatalogSyncLogs } from '@/api/catalog'
import { toastApiError } from '@/utils/api-helpers'
import type { CatalogSyncLog } from '@/types/business'
import { formatDateTime } from '@/utils/date'

const loading = ref(true)
const logs = ref<CatalogSyncLog[]>([])

onShow(() => loadData())

onPullDownRefresh(async () => {
  try {
    await loadData(true)
  } finally {
    uni.stopPullDownRefresh()
  }
})

async function loadData(silent = false) {
  if (!silent) loading.value = true
  try {
    logs.value = await fetchCatalogSyncLogs(80)
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!silent) loading.value = false
  }
}

function actionLabel(action: string) {
  const map: Record<string, string> = {
    created: '新建产品',
    updated: '更新产品',
    unchanged: '信息一致',
    skipped: '跳过',
  }
  return map[action] || action
}
</script>

<style lang="scss" scoped>
.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
}

.loading-wrap,
.empty {
  padding: 48rpx;
  text-align: center;
}

.log-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.log-card {
  padding: 24rpx 28rpx;
}

.log-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16rpx;
}

.log-action {
  font-size: 26rpx;
  font-weight: 600;

  &.created {
    color: $color-wechat;
  }

  &.updated {
    color: $color-primary;
  }

  &.unchanged {
    color: $color-text-secondary;
  }

  &.skipped {
    color: $color-danger;
  }
}

.log-time {
  font-size: 22rpx;
  color: $color-text-secondary;
}

.log-product {
  display: block;
  margin-top: 10rpx;
  font-size: 28rpx;
  color: $color-text;
}

.log-fields,
.log-error {
  display: block;
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
  line-height: 1.4;
}

.log-error {
  color: $color-danger;
}
</style>
