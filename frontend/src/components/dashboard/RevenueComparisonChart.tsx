import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import type { DataTrust, RegionalRevenue } from '../../api/dashboard'

export function RevenueComparisonChart({
  data,
  trust,
}: {
  data: RegionalRevenue[]
  trust: DataTrust
}) {
  const [showUnadjusted, setShowUnadjusted] = useState(false)

  const q2Total = data.reduce((sum, r) => sum + r.q2_final, 0)
  const restated = trust.q1_restated_total_cr
  const unadjusted = trust.q1_unadjusted_total_cr
  const growthRestated = (q2Total / restated - 1) * 100
  const growthUnadjusted = (q2Total / unadjusted - 1) * 100

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-semibold">Regional revenue (Rs Cr)</h2>
          <p className="text-sm text-slate-500">Q1 restated vs Q2 final</p>
        </div>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-600">
          <input
            type="checkbox"
            checked={showUnadjusted}
            onChange={(e) => setShowUnadjusted(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300"
          />
          Compare unadjusted Q1 total
        </label>
      </div>

      <div className="mt-4 h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="region" tickLine={false} />
            <YAxis tickLine={false} axisLine={false} />
            <Tooltip formatter={(v) => `${Number(v).toFixed(1)} Cr`} />
            <Legend />
            <Bar
              dataKey="q1_restated"
              name="Q1 (restated)"
              fill="#94a3b8"
              radius={[4, 4, 0, 0]}
            />
            <Bar
              dataKey="q2_final"
              name="Q2 (final)"
              fill="#4f46e5"
              radius={[4, 4, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {showUnadjusted && (
        <dl className="mt-4 grid gap-3 rounded-lg bg-slate-50 p-4 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-slate-500">Q1 unadjusted</dt>
            <dd className="font-semibold">{unadjusted.toFixed(1)} Cr</dd>
            <dd className="text-xs text-slate-500">
              Q2 growth {growthUnadjusted >= 0 ? '+' : ''}
              {growthUnadjusted.toFixed(1)}%
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Q1 restated</dt>
            <dd className="font-semibold">{restated.toFixed(1)} Cr</dd>
            <dd className="text-xs text-slate-500">
              {(restated - unadjusted).toFixed(1)} Cr distributor incentives
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Q2 final</dt>
            <dd className="font-semibold">{q2Total.toFixed(1)} Cr</dd>
            <dd className="text-xs text-slate-500">
              Like-for-like +{growthRestated.toFixed(1)}%
            </dd>
          </div>
        </dl>
      )}
    </section>
  )
}
