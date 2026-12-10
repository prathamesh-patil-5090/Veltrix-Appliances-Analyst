import apiClient, { getAccessToken, type AppRole } from './client'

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

export async function askAnalystStream(
  sessionId: string,
  question: string,
  role: AppRole,
  handlers: {
    onStatus?: (step: string, label: string) => void
    onDelta?: (text: string) => void
  },
): Promise<AskResponse> {
  const base = (apiClient.defaults.baseURL || '').replace(/\/$/, '')
  const token = getAccessToken()
  const res = await fetch(`${base}/api/v1/chat/ask/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    credentials: 'include',
    body: JSON.stringify({
      session_id: sessionId,
      question,
      role,
    }),
  })
  if (!res.ok || !res.body) {
    let detail = `Request failed (${res.status})`
    try {
      const err = (await res.json()) as { detail?: string }
      if (err?.detail) detail = err.detail
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail)
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finalResponse: AskResponse | null = null

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const frames = buffer.split('\n\n')
    buffer = frames.pop() ?? ''

    for (const frame of frames) {
      let eventName = 'message'
      const dataLines: string[] = []
      for (const line of frame.split('\n')) {
        if (line.startsWith('event:')) eventName = line.slice(6).trim()
        else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
      }
      if (dataLines.length === 0) continue
      const payload = JSON.parse(dataLines.join('\n')) as Record<string, unknown>
      if (eventName === 'status') {
        handlers.onStatus?.(String(payload.step ?? ''), String(payload.label ?? ''))
      } else if (eventName === 'delta') {
        handlers.onDelta?.(String(payload.text ?? ''))
      } else if (eventName === 'done') {
        finalResponse = payload as unknown as AskResponse
      } else if (eventName === 'error') {
        throw new Error(String(payload.detail ?? 'The analyst could not answer that'))
      }
    }
  }

  if (!finalResponse) {
    throw new Error('Stream ended before a final answer was received')
  }
  return finalResponse
}

export async function exportChatSession(sessionId: string): Promise<Blob> {
  const { data } = await apiClient.get<Blob>(`/api/v1/chat/sessions/${sessionId}/export`, {
    responseType: 'blob',
  })
  return data
}
