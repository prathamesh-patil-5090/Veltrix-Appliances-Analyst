import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import type { ComplaintCause } from '../../api/dashboard'

export function ComplaintsBreakdownChart({ data }: { data: ComplaintCause[] }) {
  const spike = data.find((c) => c.highlight)

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="font-semibold">Service complaints by root cause</h2>
      <p className="text-sm text-slate-500">
        Q1 vs Q2
        {spike && (
          <>
            {' · '}
            <span className="font-medium text-red-600">
              {spike.cause} spike: {spike.q1} to {spike.q2}
            </span>
          </>
        )}
      </p>

      <div className="mt-4 h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="cause" tickLine={false} />
            <YAxis tickLine={false} axisLine={false} />
            <Tooltip />
            <Legend />
            <Bar dataKey="q1" name="Q1" fill="#94a3b8" radius={[4, 4, 0, 0]} />
            <Bar dataKey="q2" name="Q2" radius={[4, 4, 0, 0]}>
              {data.map((c) => (
                <Cell key={c.cause} fill={c.highlight ? '#dc2626' : '#4f46e5'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
