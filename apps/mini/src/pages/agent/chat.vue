<template>
  <view class="page">
    <view v-if="session" class="meta card">
      <text class="meta-model">模型 {{ session.model }}</text>
      <text class="meta-new" @tap="newSession">新对话</text>
    </view>

    <scroll-view
      class="messages"
      scroll-y
      :scroll-top="scrollTop"
      scroll-with-animation
    >
      <view v-if="!session?.messages.length && !loading" class="empty">
        <text class="empty-title">AI 助手</text>
        <text class="empty-hint">可问产品同步、接龙解析、操作指引等</text>
        <view class="samples">
          <text class="sample" @tap="useSample('今天同步的产品图片为什么糊？')">今天同步的图片为什么糊？</text>
          <text class="sample" @tap="useSample('怎么开启群公告自动同步产品？')">怎么开启自动同步？</text>
        </view>
      </view>
      <view
        v-for="(m, idx) in session?.messages || []"
        :key="idx"
        class="row"
        :class="m.role"
      >
        <view class="bubble">
          <text class="text">{{ m.content }}</text>
          <text v-if="m.role === 'assistant' && m.latency_ms" class="latency">
            {{ formatLatency(m.latency_ms) }}
          </text>
        </view>
      </view>
      <view v-if="loading" class="row assistant">
        <view class="bubble typing">思考中…</view>
      </view>
      <view class="scroll-pad" />
    </scroll-view>

    <view class="composer card">
      <textarea
        v-model="input"
        class="input"
        placeholder="输入问题，发送咨询 AI"
        :disabled="!session || loading || booting"
        :maxlength="2000"
        :show-confirm-bar="false"
        auto-height
        :cursor-spacing="24"
      />
      <button
        class="send-btn btn-primary"
        :loading="loading"
        :disabled="!session || !input.trim() || loading || booting"
        @tap="send"
      >
        发送
      </button>
    </view>
    <view class="safe-bottom" />
  </view>
</template>

<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import {
  createAgentChatSession,
  deleteAgentChatSession,
  sendAgentChatMessage,
  type AgentChatSession,
} from '@/api/agent-chat'
import { toastApiError } from '@/utils/api-helpers'

const session = ref<AgentChatSession | null>(null)
const input = ref('')
const loading = ref(false)
const booting = ref(false)
const scrollTop = ref(0)

async function scrollBottom() {
  await nextTick()
  scrollTop.value += 9999
}

function formatLatency(ms: number) {
  return `${(ms / 1000).toFixed(1)}s`
}

function useSample(text: string) {
  input.value = text
}

async function newSession() {
  booting.value = true
  try {
    if (session.value?.id) {
      try {
        await deleteAgentChatSession(session.value.id)
      } catch {
        /* ignore */
      }
    }
    const res = await createAgentChatSession()
    session.value = res.session
    input.value = ''
    await scrollBottom()
  } catch (e) {
    toastApiError(e, '无法连接 AI 助手')
  } finally {
    booting.value = false
  }
}

async function send() {
  const text = input.value.trim()
  if (!text || !session.value || loading.value) return
  loading.value = true
  const snapshot = text
  input.value = ''
  session.value.messages.push({ role: 'user', content: snapshot })
  await scrollBottom()
  try {
    const res = await sendAgentChatMessage(session.value.id, snapshot)
    session.value = res.session
    await scrollBottom()
  } catch (e) {
    session.value.messages.pop()
    input.value = snapshot
    toastApiError(e, '发送失败')
  } finally {
    loading.value = false
  }
}

onLoad(() => {
  newSession()
})
</script>

<style scoped lang="scss">
.page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: $color-bg;
  padding: 24rpx;
  box-sizing: border-box;
}

.meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20rpx 24rpx;
  margin-bottom: 16rpx;
}

.meta-model {
  font-size: 24rpx;
  color: $color-text-secondary;
}

.meta-new {
  font-size: 26rpx;
  color: $color-primary;
}

.messages {
  flex: 1;
  height: 0;
  min-height: 60vh;
}

.empty {
  padding: 48rpx 24rpx;
  text-align: center;
}

.empty-title {
  display: block;
  font-size: 34rpx;
  font-weight: 600;
  color: $color-text;
}

.empty-hint {
  display: block;
  margin-top: 12rpx;
  font-size: 26rpx;
  color: $color-text-secondary;
}

.samples {
  margin-top: 32rpx;
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.sample {
  font-size: 26rpx;
  color: $color-primary;
  padding: 16rpx 24rpx;
  background: rgba(197, 142, 75, 0.1);
  border-radius: 12rpx;
}

.row {
  display: flex;
  margin-bottom: 20rpx;
  padding: 0 8rpx;
}

.row.user {
  justify-content: flex-end;
}

.row.assistant {
  justify-content: flex-start;
}

.bubble {
  max-width: 82%;
  padding: 20rpx 24rpx;
  border-radius: 16rpx;
}

.row.user .bubble {
  background: $color-primary;
  color: #fff;
  border-bottom-right-radius: 6rpx;
}

.row.assistant .bubble {
  background: #fff;
  border: 1rpx solid $color-border;
  border-bottom-left-radius: 6rpx;
}

.text {
  font-size: 28rpx;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
}

.latency {
  display: block;
  margin-top: 8rpx;
  font-size: 22rpx;
  color: $color-text-secondary;
}

.row.user .latency {
  color: rgba(255, 255, 255, 0.75);
}

.typing {
  font-size: 26rpx;
  color: $color-text-secondary;
}

.scroll-pad {
  height: 24rpx;
}

.composer {
  margin-top: 16rpx;
  padding: 20rpx;
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.input {
  width: 100%;
  min-height: 80rpx;
  max-height: 200rpx;
  font-size: 28rpx;
  line-height: 1.5;
}

.send-btn {
  width: 100%;
}

.safe-bottom {
  height: env(safe-area-inset-bottom);
}
</style>
