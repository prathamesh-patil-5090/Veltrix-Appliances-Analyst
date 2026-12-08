import { Loader2 } from 'lucide-react'
import { useEffect, useState } from 'react'

import { fetchDashboard, type DashboardData } from '../api/dashboard'
import { getErrorMessage } from '../api/errors'
import { ComplaintsBreakdownChart } from '../components/dashboard/ComplaintsBreakdownChart'
import { DataTrustBanner } from '../components/dashboard/DataTrustBanner'
import { KpiCardGrid } from '../components/dashboard/KpiCardGrid'
import { RevenueComparisonChart } from '../components/dashboard/RevenueComparisonChart'

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    fetchDashboard()
      .then((d) => {
        if (!cancelled) setData(d)
      })
      .catch((err) => {
        if (!cancelled) setError(getErrorMessage(err, 'Failed to load dashboard'))
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (error) {
    return (
      <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        {error}
      </div>
    )
  }

  if (!data) {
    return (
      <div className="flex items-center gap-2 text-slate-500">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Loading dashboard…
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
        <p className="text-sm text-slate-500">Q2 business review at a glance</p>
      </div>

      <KpiCardGrid kpis={data.kpis} />

      <div className="grid gap-6 lg:grid-cols-2">
        <RevenueComparisonChart data={data.regional_revenue} trust={data.data_trust} />
        <ComplaintsBreakdownChart data={data.complaints} />
      </div>

      <DataTrustBanner trust={data.data_trust} />
    </div>
  )
}
