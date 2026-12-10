import apiClient, { type AppRole } from './client'

export type Kpi = {
  key: string
  label: string
  display: string
  delta: string | null
  delta_label: string | null
  sentiment: 'positive' | 'negative' | 'neutral'
  source: string
}

export type RegionalRevenue = {
  region: string
  q1_restated: number
  q2_final: number
}

export type ComplaintCause = {
  cause: string
  q1: number
  q2: number
  highlight: boolean
}

export type DataTrust = {
  excluded_draft_label: string
  excluded_draft_value_cr: number
  q1_unadjusted_total_cr: number
  q1_restated_total_cr: number
  note: string
}

export type DashboardData = {
  role: AppRole
  kpis: Kpi[]
  regional_revenue: RegionalRevenue[]
  complaints: ComplaintCause[]
  data_trust: DataTrust
  refreshed_at: string | null
  refresh_status: string | null
  refresh_detail: string | null
}

export async function fetchDashboard(): Promise<DashboardData> {
  const { data } = await apiClient.get<DashboardData>('/api/v1/dashboard')
  return data
}

export async function refreshDashboard(): Promise<DashboardData> {
  const { data } = await apiClient.post<DashboardData>('/api/v1/dashboard/refresh')
  return data
}
