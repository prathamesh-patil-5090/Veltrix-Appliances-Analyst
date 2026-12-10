import apiClient, { type AppRole } from './client'

export type Citation = {
  chunk_id: string
  filename: string
  section_label: string
  doc_status: string
  snippet: string
}

export type ChartSeries = {
  key: string
  name: string
}

export type ChartSpec = {
  chart_type: 'bar' | 'line'
  title: string
  x_key: string
  series: ChartSeries[]
  data: Record<string, string | number>[]
}

export type ChatMessage = {
  id: string
  turn_index: number
  sender_role: 'user' | 'assistant'
  content: string
  latency_ms: number | null
  abstained: boolean
  chart: ChartSpec | null
  citations: Citation[]
  created_at: string
}

export type ChatSession = {
  session_id: string
  role: AppRole
  session_name: string | null
  created_at: string
  last_active_at?: string | null
  messages?: ChatMessage[]
}

export type ChatSessionList = {
  items: ChatSession[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export type AskResponse = {
  message_id: string
  answer: string
  citations: Citation[]
  chart: ChartSpec | null
  abstained: boolean
  latency_ms: number
}

export async function listChatSessions(params?: {
  page?: number
  page_size?: number
  q?: string
  role?: AppRole
}): Promise<ChatSessionList> {
  const { data } = await apiClient.get<ChatSessionList>('/api/v1/chat/sessions', { params })
  return data
}

export async function renameChatSession(sessionId: string, sessionName: string): Promise<ChatSession> {
  const { data } = await apiClient.patch<ChatSession>(`/api/v1/chat/sessions/${sessionId}`, {
    session_name: sessionName,
  })
  return data
}

export async function deleteChatSession(sessionId: string): Promise<void> {
  await apiClient.delete(`/api/v1/chat/sessions/${sessionId}`)
}

export async function editChatQuestion(
  sessionId: string,
  messageId: string,
  question: string,
  role: AppRole,
): Promise<ChatSession> {
  const { data } = await apiClient.post<ChatSession>('/api/v1/chat/edit', {
    session_id: sessionId,
    message_id: messageId,
    question,
    role,
  })
  return data
}

export async function regenerateChatAnswer(
  sessionId: string,
  messageId: string,
  role: AppRole,
): Promise<ChatSession> {
  const { data } = await apiClient.post<ChatSession>('/api/v1/chat/regenerate', {
    session_id: sessionId,
    message_id: messageId,
    role,
  })
  return data
}

export async function createChatSession(role: AppRole): Promise<ChatSession> {
  const { data } = await apiClient.post<ChatSession>('/api/v1/chat/sessions', { role })
  return data
}

export async function getChatSession(sessionId: string): Promise<ChatSession> {
  const { data } = await apiClient.get<ChatSession>(`/api/v1/chat/sessions/${sessionId}`)
  return data
}

export async function askAnalyst(
  sessionId: string,
  question: string,
  role: AppRole,
): Promise<AskResponse> {
  const { data } = await apiClient.post<AskResponse>('/api/v1/chat/ask', {
    session_id: sessionId,
    question,
    role,
  })
  return data
}

export async function exportChatSession(sessionId: string): Promise<Blob> {
  const { data } = await apiClient.get<Blob>(`/api/v1/chat/sessions/${sessionId}/export`, {
    responseType: 'blob',
  })
  return data
}
