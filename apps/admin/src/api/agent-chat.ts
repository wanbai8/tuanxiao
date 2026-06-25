import { api } from './http'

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

export const agentChatApi = {
  createSession: () =>
    api<{ session: AgentChatSession }>('/api/v1/admin/agent/chat/sessions', { method: 'POST' }),
  getSession: (id: string) => api<AgentChatSession>(`/api/v1/admin/agent/chat/sessions/${id}`),
  deleteSession: (id: string) =>
    api<void>(`/api/v1/admin/agent/chat/sessions/${id}`, { method: 'DELETE' }),
  send: (sessionId: string, content: string) =>
    api<{ session: AgentChatSession; reply: string; latency_ms: number; status: string }>(
      `/api/v1/admin/agent/chat/sessions/${sessionId}/messages`,
      { method: 'POST', body: JSON.stringify({ content }) },
    ),
}
