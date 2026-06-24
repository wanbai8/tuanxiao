<template>
  <view class="page">
    <view class="info card">
      <text class="info-icon">ℹ</text>
      <text class="info-text">将按当前筛选条件导出</text>
    </view>

    <view class="section card">
      <text class="section-label">导出格式</text>
      <view class="format-row">
        <view
          class="format-card"
          :class="{ active: format === 'xlsx' }"
          @tap="format = 'xlsx'"
        >
          <text class="format-name">Excel</text>
          <text class="format-tag">推荐</text>
        </view>
        <view
          class="format-card"
          :class="{ active: format === 'csv' }"
          @tap="format = 'csv'"
        >
          <text class="format-name">CSV</text>
        </view>
      </view>

      <view class="check-row" @tap="includeSummary = !includeSummary">
        <view class="checkbox" :class="{ checked: includeSummary }">
          <text v-if="includeSummary" class="check">✓</text>
        </view>
        <text>包含汇总表</text>
      </view>
      <view class="check-row" @tap="includeDetail = !includeDetail">
        <view class="checkbox" :class="{ checked: includeDetail }">
          <text v-if="includeDetail" class="check">✓</text>
        </view>
        <text>包含明细 sheet</text>
      </view>
    </view>

    <view v-if="preview" class="preview card">
      <text>预览：{{ preview.group_count }}个群 · {{ preview.from }} ~ {{ preview.to }}</text>
      <text class="preview-sub">预估约 {{ preview.estimated_rows }} 条明细</text>
    </view>

    <view class="footer safe-bottom">
      <button class="export-btn btn-primary" :loading="exporting" @tap="handleExport">
        {{ exporting ? '正在生成…' : '生成并下载' }}
      </button>
      <text class="footer-note">可分享至文件传输助手</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { exportReport, fetchExportPreview } from '@/api/stats'
import { useStatsFilterStore } from '@/stores/stats-filter'
import { downloadOrCopy, toastApiError } from '@/utils/api-helpers'
import type { ExportPreview } from '@/types/business'

const statsFilter = useStatsFilterStore()
const format = ref<'xlsx' | 'csv'>('xlsx')
const includeSummary = ref(true)
const includeDetail = ref(true)
const preview = ref<ExportPreview | null>(null)
const exporting = ref(false)

onLoad(async () => {
  try {
    preview.value = await fetchExportPreview({
      chat_ids: statsFilter.chatIds,
      from: statsFilter.from,
      to: statsFilter.to,
    })
  } catch (e) {
    toastApiError(e, '预览加载失败')
  }
})

async function handleExport() {
  exporting.value = true
  try {
    const url = await exportReport({
      format: format.value,
      include_summary: includeSummary.value,
      include_detail: includeDetail.value,
      chat_ids: statsFilter.chatIds,
      from: statsFilter.from,
      to: statsFilter.to,
    })
    const name = url.split('/').pop() || 'report'
    await downloadOrCopy(url, name)
  } catch (e) {
    toastApiError(e, '导出失败')
  } finally {
    exporting.value = false
  }
}
</script>

<style lang="scss" scoped>
@import '@/styles/tokens.scss';

.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: 220rpx;
}

.info {
  display: flex;
  align-items: center;
  gap: 16rpx;
  padding: 24rpx 28rpx;
  margin-bottom: 16rpx;
}

.info-icon {
  width: 40rpx;
  height: 40rpx;
  line-height: 40rpx;
  text-align: center;
  background: $color-primary-light;
  color: $color-primary;
  border-radius: 50%;
  font-size: 24rpx;
  font-weight: 700;
}

.info-text {
  font-size: 28rpx;
  color: $color-text;
}

.section {
  padding: 28rpx;
  margin-bottom: 16rpx;
}

.section-label {
  display: block;
  font-size: 26rpx;
  color: $color-text-secondary;
  margin-bottom: 20rpx;
}

.format-row {
  display: flex;
  gap: 20rpx;
  margin-bottom: 28rpx;
}

.format-card {
  flex: 1;
  padding: 32rpx 24rpx;
  border: 2rpx solid $color-border;
  border-radius: $radius-card;
  text-align: center;

  &.active {
    border-color: $color-primary;
    background: $color-primary-light;
  }
}

.format-name {
  display: block;
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.format-tag {
  display: inline-block;
  margin-top: 8rpx;
  font-size: 20rpx;
  color: $color-primary;
}

.check-row {
  display: flex;
  align-items: center;
  gap: 16rpx;
  padding: 16rpx 0;
  font-size: 28rpx;
  color: $color-text;
}

.checkbox {
  width: 32rpx;
  height: 32rpx;
  border: 2rpx solid $color-border;
  border-radius: 6rpx;
  display: flex;
  align-items: center;
  justify-content: center;

  &.checked {
    background: $color-primary;
    border-color: $color-primary;
  }
}

.check {
  color: #fff;
  font-size: 20rpx;
}

.preview {
  padding: 28rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
  line-height: 1.8;
}

.preview-sub {
  display: block;
  margin-top: 4rpx;
}

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 20rpx 24rpx;
  padding-bottom: calc(20rpx + env(safe-area-inset-bottom));
  background: #fff;
  border-top: 1rpx solid $color-border;
}

.export-btn {
  width: 100%;
  height: 88rpx;
  line-height: 88rpx;
  font-size: 30rpx;
}

.footer-note {
  display: block;
  text-align: center;
  margin-top: 16rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
}
</style>
