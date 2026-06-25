<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Delete, Promotion } from '@element-plus/icons-vue'
import PageHeader from '@/components/PageHeader.vue'
import { agentChatApi } from '@/api'
import type { AgentChatMessage, AgentChatSession } from '@/api/agent-chat'

const session = ref<AgentChatSession | null>(null)
const input = ref('')
const loading = ref(false)
const booting = ref(false)
const listRef = ref<HTMLElement | null>(null)

async function scrollBottom() {
  await nextTick()
  const el = listRef.value
  if (el) el.scrollTop = el.scrollHeight
}

async function newSession() {
  booting.value = true
  try {
    const res = await agentChatApi.createSession()
    session.value = res.session
    input.value = ''
    await scrollBottom()
  } catch (e) {
    ElMessage.error(e instanceof Error ? e.message : '创建会话失败')
  } finally {
    booting.value = false
  }
}

async function send() {
  const text = input.value.trim()
  if (!text || !session.value || loading.value) return
  loading.value = true
  input.value = ''
  session.value.messages.push({ role: 'user', content: text })
  await scrollBottom()
  try {
    const res = await agentChatApi.send(session.value.id, text)
    session.value = res.session
    await scrollBottom()
  } catch (e) {
    session.value.messages.pop()
    input.value = text
    ElMessage.error(e instanceof Error ? e.message : '发送失败')
  } finally {
    loading.value = false
  }
}

async function clearSession() {
  if (!session.value) return
  const id = session.value.id
  try {
    await agentChatApi.deleteSession(id)
  } catch {
    /* ignore */
  }
  await newSession()
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}

function formatLatency(msg: AgentChatMessage) {
  if (!msg.latency_ms) return ''
  return `${(msg.latency_ms / 1000).toFixed(1)}s`
}

onMounted(() => {
  newSession()
})
</script>

<template>
  <div class="agent-chat-page">
    <PageHeader title="Agent 助手" subtitle="对接 Cursor Agent，可查询代码库与业务逻辑">
      <el-button :icon="Delete" :disabled="booting || loading" @click="clearSession">新对话</el-button>
    </PageHeader>

    <el-card v-loading="booting" shadow="never" class="chat-card">
      <div v-if="session" class="meta">
        <span>模型 {{ session.model }}</span>
        <span class="dot">·</span>
        <span class="workspace" :title="session.workspace">{{ session.workspace }}</span>
      </div>

      <div ref="listRef" class="messages">
        <div v-if="!session?.messages.length" class="empty">
          <p>例如：</p>
          <ul>
            <li>今天产品同步为什么图片不是原图？</li>
            <li>接龙解析 confidence=low 的常见原因？</li>
            <li>帮我在产品库加「口味图手动编辑」的测试清单</li>
          </ul>
        </div>
        <div
          v-for="(m, idx) in session?.messages || []"
          :key="idx"
          class="row"
          :class="m.role"
        >
          <div class="bubble">
            <pre class="text">{{ m.content }}</pre>
            <span v-if="m.role === 'assistant' && m.latency_ms" class="latency">{{ formatLatency(m) }}</span>
          </div>
        </div>
        <div v-if="loading" class="row assistant">
          <div class="bubble typing">思考中…</div>
        </div>
      </div>

      <div class="composer">
        <el-input
          v-model="input"
          type="textarea"
          :rows="3"
          resize="none"
          placeholder="输入问题，Enter 发送，Shift+Enter 换行"
          :disabled="!session || loading"
          @keydown="onKeydown"
        />
        <el-button
          type="primary"
          :icon="Promotion"
          :loading="loading"
          :disabled="!session || !input.trim()"
          @click="send"
        >
          发送
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.agent-chat-page {
  height: calc(100vh - 120px);
  display: flex;
  flex-direction: column;
}
.chat-card {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.chat-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 0;
}
.meta {
  padding: 10px 16px;
  font-size: 12px;
  color: var(--tx-muted);
  border-bottom: 1px solid #ece8e0;
  display: flex;
  align-items: center;
  gap: 6px;
}
.workspace {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 60%;
}
.messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #faf8f4;
}
.empty {
  color: var(--tx-muted);
  font-size: 13px;
}
.empty ul {
  margin: 8px 0 0;
  padding-left: 20px;
}
.row {
  display: flex;
  margin-bottom: 12px;
}
.row.user {
  justify-content: flex-end;
}
.row.assistant {
  justify-content: flex-start;
}
.bubble {
  max-width: min(720px, 88%);
  padding: 10px 14px;
  border-radius: 12px;
  position: relative;
}
.row.user .bubble {
  background: #c58e4b;
  color: #fff;
  border-bottom-right-radius: 4px;
}
.row.assistant .bubble {
  background: #fff;
  border: 1px solid #e8e4dc;
  border-bottom-left-radius: 4px;
}
.text {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 14px;
  line-height: 1.55;
}
.latency {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  color: var(--tx-muted);
}
.typing {
  color: var(--tx-muted);
  font-size: 13px;
}
.composer {
  display: flex;
  gap: 12px;
  padding: 12px 16px;
  border-top: 1px solid #ece8e0;
  align-items: flex-end;
}
.composer .el-button {
  height: 40px;
}
</style>
