import type { AppRole } from './client'
import apiClient from './client'

export type ActivityCitation = {
  filename: string
  section_label: string
  doc_status: string
  snippet: string
}

export type ActivityTurn = {
  id: string
  created_at: string
  user_id: string
  user_name: string
  user_email: string
  session_id: string
  session_name: string | null
  session_role: AppRole
  question: string
  answer: string | null
  abstained: boolean
  latency_ms: number | null
  has_chart: boolean
  citations: ActivityCitation[]
}

export type ActivityPage = {
  items: ActivityTurn[]
  total: number
  page: number
  page_size: number
  turns: number
  answered: number
  abstained: number
}

export type ActivityQuery = {
  page: number
  pageSize: number
  q?: string
  role?: AppRole | ''
  outcome?: 'answered' | 'abstained' | ''
  start?: string
  end?: string
}

export async function listActivity(query: ActivityQuery): Promise<ActivityPage> {
  const { data } = await apiClient.get<ActivityPage>('/api/v1/activity', {
    params: {
      page: query.page,
      page_size: query.pageSize,
      q: query.q || undefined,
      role: query.role || undefined,
      outcome: query.outcome || undefined,
      start: query.start || undefined,
      end: query.end || undefined,
    },
  })
  return data
}
