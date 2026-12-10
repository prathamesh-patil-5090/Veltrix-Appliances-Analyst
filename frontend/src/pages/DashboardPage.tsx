import { Loader2, RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'

import { fetchDashboard, refreshDashboard, type DashboardData } from '../api/dashboard'
import { getErrorMessage } from '../api/errors'
import { ComplaintsBreakdownChart } from '../components/dashboard/ComplaintsBreakdownChart'
import { DataTrustBanner } from '../components/dashboard/DataTrustBanner'
import { KpiCardGrid } from '../components/dashboard/KpiCardGrid'
import { RevenueComparisonChart } from '../components/dashboard/RevenueComparisonChart'
import { useRole } from '../context/RoleContext'

function formatRefreshed(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export default function DashboardPage() {
  const { canUseLeadership } = useRole()
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)

  async function onRefresh() {
    setRefreshing(true)
    try {
      setData(await refreshDashboard())
      setError(null)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not refresh the dashboard'))
    } finally {
      setRefreshing(false)
    }
  }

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

  if (error && !data) {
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
      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
          <p className="text-sm text-slate-500">
            Q2 business review at a glance
            {data.refreshed_at ? ` · Updated ${formatRefreshed(data.refreshed_at)}` : ''}
          </p>
          {data.refresh_status === 'partial' && data.refresh_detail && (
            <p className="mt-1 text-sm text-amber-700">{data.refresh_detail}</p>
          )}
        </div>
        {canUseLeadership && (
          <button
            type="button"
            onClick={() => void onRefresh()}
            disabled={refreshing}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} aria-hidden />
            
          </button>
        )}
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
