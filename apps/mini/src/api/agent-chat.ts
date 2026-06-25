import { request } from './http'

export interface AgentChatMessage {
  role: 'user' | 'assistant' | string
  content: string
  latency_ms?: number | null
}

export interface AgentChatSession {
  id: string
  model: string
  workspace: string
  messages: AgentChatMessage[]
}

const AGENT_TIMEOUT_MS = 180_000

export function createAgentChatSession() {
  return request<{ session: AgentChatSession }>('/api/v1/agent/chat/sessions', {
    method: 'POST',
    auth: true,
    timeout: 30_000,
  })
}

export function sendAgentChatMessage(sessionId: string, content: string) {
  return request<{ session: AgentChatSession; reply: string; latency_ms: number; status: string }>(
    `/api/v1/agent/chat/sessions/${sessionId}/messages`,
    {
      method: 'POST',
      auth: true,
      data: { content },
      timeout: AGENT_TIMEOUT_MS,
    },
  )
}

export function deleteAgentChatSession(sessionId: string) {
  return request<void>(`/api/v1/agent/chat/sessions/${sessionId}`, {
    method: 'DELETE',
    auth: true,
  })
}
