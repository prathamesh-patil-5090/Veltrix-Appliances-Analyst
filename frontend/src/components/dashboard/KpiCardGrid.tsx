import {
  Headset,
  IndianRupee,
  Package,
  Percent,
  TrendingDown,
  TrendingUp,
  type LucideIcon,
} from 'lucide-react'

import type { Kpi } from '../../api/dashboard'

const visuals: Record<string, { icon: LucideIcon; bar: string; tile: string }> = {
  net_revenue: {
    icon: IndianRupee,
    bar: 'bg-indigo-500',
    tile: 'bg-indigo-600',
  },
  gross_margin: {
    icon: Percent,
    bar: 'bg-emerald-500',
    tile: 'bg-emerald-600',
  },
  units_sold: {
    icon: Package,
    bar: 'bg-sky-500',
    tile: 'bg-sky-600',
  },
  service_complaints: {
    icon: Headset,
    bar: 'bg-rose-500',
    tile: 'bg-rose-600',
  },
}

const fallback = {
  icon: Package,
  bar: 'bg-slate-400',
  tile: 'bg-slate-700',
}

const pillStyles: Record<Kpi['sentiment'], string> = {
  positive: 'bg-emerald-50 text-emerald-700',
  negative: 'bg-rose-50 text-rose-700',
  neutral: 'bg-slate-100 text-slate-600',
}

export function KpiCardGrid({ kpis }: { kpis: Kpi[] }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {kpis.map((kpi) => {
        const look = visuals[kpi.key] ?? fallback
        const Icon = look.icon
        const TrendIcon = kpi.sentiment === 'negative' ? TrendingDown : TrendingUp
        return (
          <article
            key={kpi.key}
            className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <span className={`absolute inset-y-0 left-0 w-1 ${look.bar}`} aria-hidden />
            <div className="flex items-start justify-between gap-3">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                {kpi.label}
              </p>
              <div
                className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-white shadow-sm ${look.tile}`}
              >
                <Icon className="h-5 w-5" aria-hidden />
              </div>
            </div>
            <p className="mt-3 text-3xl font-semibold tracking-tight text-slate-900">
              {kpi.display}
            </p>
            <div className="mt-3 flex min-h-6 flex-wrap items-center gap-x-2 gap-y-1">
              {kpi.delta && (
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${pillStyles[kpi.sentiment]}`}
                >
                  <TrendIcon className="h-3.5 w-3.5" aria-hidden />
                  {kpi.delta}
                </span>
              )}
              {kpi.delta_label && (
                <span className="text-xs text-slate-500">{kpi.delta_label}</span>
              )}
            </div>
            <p className="mt-4 truncate text-xs text-slate-400" title={kpi.source}>
              {kpi.source}
            </p>
          </article>
        )
      })}
    </div>
  )
}
