<template>
  <view class="page">
    <view class="search-card card">
      <text class="label required">产品名称</text>
      <input
        v-model="productName"
        class="name-input"
        placeholder="输入标准品名，如：鲜肉包、荔枝"
        confirm-type="search"
        @confirm="handleMatch"
      />
      <text class="hint">系统会在已订阅群聊中，按此名称匹配团长开团公告</text>
      <button class="match-btn btn-primary" :loading="matching" @tap="handleMatch">
        匹配开团公告
      </button>
    </view>

    <view v-if="matched" class="matched-card card" @tap="goEditWithMatch">
      <view class="matched-head">
        <text class="matched-tag">已匹配</text>
        <text class="matched-time">{{ formatTime(matched.sent_at) }}</text>
      </view>
      <text class="matched-title">{{ matched.title }}</text>
      <text class="matched-chat">{{ matched.chat_name || '群聊' }}</text>
      <text class="matched-preview">{{ matchedPreview }}</text>
      <text class="matched-action">点击继续填写 →</text>
    </view>

    <view v-if="productName.trim() && !matching && searched && !matched" class="no-match card">
      <text class="no-match-text">未找到与「{{ productName.trim() }}」匹配的开团公告</text>
      <text class="no-match-hint">可改名称重试，或从下方列表手动选择</text>
    </view>

    <view class="section-head">
      <text class="section-title">近期开团公告</text>
      <text v-if="productName.trim()" class="section-sub">已按名称筛选</text>
    </view>

    <view v-if="loading" class="loading-wrap">
      <text class="text-secondary">加载中…</text>
    </view>

    <view v-else-if="filteredItems.length" class="ann-list">
      <view
        v-for="item in filteredItems"
        :key="item.message_id"
        class="ann-card card"
        @tap="pick(item)"
      >
        <view class="ann-head">
          <text class="ann-title">{{ item.title }}</text>
          <text class="ann-time">{{ formatTime(item.sent_at) }}</text>
        </view>
        <text class="ann-chat">{{ item.chat_name || '群聊' }}</text>
        <text class="ann-preview">{{ item.preview }}</text>
      </view>
    </view>

    <view v-else class="empty card">
      <text class="empty-title">{{ productName.trim() ? '无匹配公告' : '暂无开团公告' }}</text>
      <text class="empty-desc">
        {{ productName.trim()
          ? '请调整产品名称，或改用手动新增'
          : '请先输入产品名称匹配，或确认群消息已同步' }}
      </text>
    </view>

    <view class="footer">
      <button class="manual-link" @tap="goManual">改用手动新增</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onPullDownRefresh } from '@dcloudio/uni-app'
import { fetchRecentAnnouncements, previewAnnouncementFromChat } from '@/api/catalog'
import { toastApiError } from '@/utils/api-helpers'
import type { CatalogAnnouncementPreview, CatalogAnnouncementSummary } from '@/types/business'
import { formatShortDate } from '@/utils/date'

const productName = ref('')
const loading = ref(true)
const matching = ref(false)
const searched = ref(false)
const items = ref<CatalogAnnouncementSummary[]>([])
const matched = ref<CatalogAnnouncementPreview | null>(null)

const matchedPreview = computed(() => {
  const text = matched.value?.detail || matched.value?.announcement || ''
  return text.replace(/\n/g, ' ').slice(0, 100)
})

const filteredItems = computed(() => {
  const name = productName.value.trim()
  if (!name) return items.value
  const key = name.toLowerCase()
  return items.value.filter((item) => {
    const blob = `${item.title} ${item.preview}`.toLowerCase()
    return blob.includes(key) || key.includes(item.title.toLowerCase().slice(0, 2))
  })
})

onLoad(() => loadData())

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
    items.value = await fetchRecentAnnouncements(40)
  } catch (e) {
    toastApiError(e, '加载失败')
  } finally {
    if (!silent) loading.value = false
  }
}

function formatTime(iso: string | null | undefined) {
  if (!iso) return ''
  return formatShortDate(iso)
}

function buildEditUrl(extra: { message_id?: string } = {}) {
  const name = encodeURIComponent(productName.value.trim())
  const parts = [`canonical_name=${name}`]
  if (extra.message_id) {
    parts.push(`from_message_id=${encodeURIComponent(extra.message_id)}`)
  }
  return `/pages/catalog/edit?${parts.join('&')}`
}

function findLocalMatch(name: string): CatalogAnnouncementSummary | null {
  const key = name.trim()
  if (!key) return null
  const exact = items.value.filter((item) => item.title.includes(key) || key.includes(item.title))
  if (exact.length === 1) return exact[0]
  const loose = filteredItems.value
  if (loose.length === 1) return loose[0]
  return exact[0] || null
}

function applyLocalMatch(item: CatalogAnnouncementSummary) {
  matched.value = {
    found: true,
    message_id: item.message_id,
    chat_id: item.chat_id,
    chat_name: item.chat_name,
    sent_at: item.sent_at,
    title: item.title,
    canonical_name: productName.value.trim() || item.title,
    announcement: item.preview,
    detail: item.preview,
  }
}

async function handleMatch() {
  const name = productName.value.trim()
  if (!name) {
    uni.showToast({ title: '请先输入产品名称', icon: 'none' })
    return
  }
  matching.value = true
  searched.value = true
  matched.value = null
  try {
    uni.showLoading({ title: '匹配公告与配图…', mask: true })
    const preview = await previewAnnouncementFromChat({ canonical_name: name })
    if (preview.found) {
      matched.value = preview
      return
    }
    const local = findLocalMatch(name)
    if (local) {
      await loadMatchFromMessage(local.message_id, name)
      return
    }
    uni.showToast({ title: '未找到匹配公告', icon: 'none' })
  } catch (e) {
    const local = findLocalMatch(name)
    if (local) {
      try {
        await loadMatchFromMessage(local.message_id, name)
        return
      } catch {
        applyLocalMatch(local)
        uni.showToast({ title: '已用列表公告匹配', icon: 'none' })
        return
      }
    }
    toastApiError(e, '匹配失败')
  } finally {
    uni.hideLoading()
    matching.value = false
  }
}

async function loadMatchFromMessage(messageId: string, name: string) {
  const preview = await previewAnnouncementFromChat({
    message_id: messageId,
    canonical_name: name,
  })
  if (!preview.found) {
    const item = items.value.find((i) => i.message_id === messageId)
    if (item) applyLocalMatch(item)
    else uni.showToast({ title: '未找到匹配公告', icon: 'none' })
    return
  }
  matched.value = { ...preview, canonical_name: name }
}

function goEditWithMatch() {
  if (!productName.value.trim()) {
    uni.showToast({ title: '请先输入产品名称', icon: 'none' })
    return
  }
  if (!matched.value?.message_id) {
    uni.navigateTo({ url: buildEditUrl() })
    return
  }
  uni.navigateTo({ url: buildEditUrl({ message_id: matched.value.message_id }) })
}

function pick(item: CatalogAnnouncementSummary) {
  if (!productName.value.trim()) {
    uni.showModal({
      title: '请先输入产品名称',
      content: '从群聊新增需要先填写标准品名，用于匹配和统计。是否用公告标题作为品名？',
      confirmText: '用公告标题',
      success: (res) => {
        if (res.confirm) {
          productName.value = item.title
          uni.navigateTo({
            url: `/pages/catalog/edit?canonical_name=${encodeURIComponent(item.title)}&from_message_id=${encodeURIComponent(item.message_id)}`,
          })
        }
      },
    })
    return
  }
  uni.navigateTo({
    url: buildEditUrl({ message_id: item.message_id }),
  })
}

function goManual() {
  const name = productName.value.trim()
  const url = name
    ? `/pages/catalog/edit?canonical_name=${encodeURIComponent(name)}`
    : '/pages/catalog/edit'
  uni.navigateTo({ url })
}
</script>

<style lang="scss" scoped>
.page {
  min-height: 100vh;
  background: $color-bg;
  padding: 24rpx;
  padding-bottom: calc(120rpx + env(safe-area-inset-bottom));
}

.search-card {
  padding: 28rpx;
  margin-bottom: 20rpx;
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

.name-input {
  width: 100%;
  height: 80rpx;
  padding: 0 24rpx;
  font-size: 30rpx;
  color: $color-text;
  background: $color-bg;
  border-radius: 12rpx;
  box-sizing: border-box;
}

.hint {
  display: block;
  margin-top: 12rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
  line-height: 1.5;
}

.match-btn {
  margin-top: 24rpx;
  height: 80rpx;
  line-height: 80rpx;
  font-size: 28rpx;
  border-radius: 40rpx;
}

.matched-card {
  padding: 24rpx 28rpx;
  margin-bottom: 20rpx;
  border: 1rpx solid rgba(197, 142, 75, 0.35);
  background: linear-gradient(135deg, rgba(197, 142, 75, 0.08), #fff);

  &:active {
    opacity: 0.92;
  }
}

.matched-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.matched-tag {
  font-size: 22rpx;
  color: $color-primary;
  font-weight: 600;
}

.matched-time {
  font-size: 22rpx;
  color: $color-text-secondary;
}

.matched-title {
  display: block;
  margin-top: 12rpx;
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
}

.matched-chat {
  display: block;
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $color-primary;
}

.matched-preview {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.5;
}

.matched-action {
  display: block;
  margin-top: 16rpx;
  font-size: 24rpx;
  color: $color-primary;
  text-align: right;
}

.no-match {
  padding: 24rpx 28rpx;
  margin-bottom: 20rpx;
}

.no-match-text {
  display: block;
  font-size: 26rpx;
  color: $color-text;
}

.no-match-hint {
  display: block;
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.section-head {
  display: flex;
  align-items: baseline;
  gap: 12rpx;
  margin: 8rpx 4rpx 16rpx;
}

.section-title {
  font-size: 26rpx;
  font-weight: 600;
  color: $color-text;
}

.section-sub {
  font-size: 22rpx;
  color: $color-text-secondary;
}

.loading-wrap {
  padding: 48rpx;
  text-align: center;
}

.ann-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.ann-card {
  padding: 24rpx 28rpx;

  &:active {
    opacity: 0.92;
  }
}

.ann-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16rpx;
}

.ann-title {
  flex: 1;
  font-size: 30rpx;
  font-weight: 600;
  color: $color-text;
  line-height: 1.4;
}

.ann-time {
  font-size: 22rpx;
  color: $color-text-secondary;
  flex-shrink: 0;
}

.ann-chat {
  display: block;
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $color-primary;
}

.ann-preview {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.5;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.empty {
  padding: 48rpx 32rpx;
  text-align: center;
}

.empty-title {
  font-size: 28rpx;
  font-weight: 600;
}

.empty-desc {
  display: block;
  margin-top: 12rpx;
  font-size: 24rpx;
  color: $color-text-secondary;
  line-height: 1.5;
}

.footer {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 16rpx 32rpx calc(16rpx + env(safe-area-inset-bottom));
  background: rgba(255, 255, 255, 0.96);
  border-top: 1rpx solid $color-border;
}

.manual-link {
  width: 100%;
  background: transparent;
  font-size: 26rpx;
  color: $color-text-secondary;
  margin: 0;
  padding: 16rpx 0;

  &::after {
    border: none;
  }
}
</style>
