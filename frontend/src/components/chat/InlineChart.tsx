import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import type { ChartSpec } from '../../api/chat'

const COLORS = ['#4f46e5', '#0f766e', '#b45309', '#be123c']

function seriesKey(chart: ChartSpec, series: ChartSpec['series'][number], index: number): string {
  if (series.key) return series.key
  const numeric = Object.keys(chart.data[0] ?? {}).filter(
    (key) => key !== chart.x_key && typeof chart.data[0]?.[key] === 'number',
  )
  return numeric[index] ?? numeric[0] ?? ''
}

export function InlineChart({ chart }: { chart: ChartSpec }) {
  const series = chart.series
    .map((item, index) => ({ ...item, key: seriesKey(chart, item, index) }))
    .filter((item) => item.key)
  const axes = (
    <>
      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
      <XAxis dataKey={chart.x_key} tickLine={false} />
      <YAxis tickLine={false} axisLine={false} />
      <Tooltip />
      <Legend />
    </>
  )
  return (
    <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3">
      <p className="mb-2 text-sm font-medium text-slate-800">{chart.title}</p>
      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          {chart.chart_type === 'line' ? (
            <LineChart data={chart.data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
              {axes}
              {series.map((item, index) => (
                <Line
                  key={item.key}
                  type="monotone"
                  dataKey={item.key}
                  name={item.name || item.key}
                  stroke={COLORS[index % COLORS.length]}
                  strokeWidth={2}
                  dot={false}
                />
              ))}
            </LineChart>
          ) : (
            <BarChart data={chart.data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
              {axes}
              {series.map((item, index) => (
                <Bar
                  key={item.key}
                  dataKey={item.key}
                  name={item.name || item.key}
                  fill={COLORS[index % COLORS.length]}
                  radius={[4, 4, 0, 0]}
                />
              ))}
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  )
}
