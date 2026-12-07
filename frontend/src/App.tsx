import { Shield } from 'lucide-react'

function App() {
  const appName = import.meta.env.APP_NAME
  const apiBase = import.meta.env.VITE_API_BASE_URL

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="mx-auto flex max-w-5xl items-center gap-3">
          <Shield className="h-6 w-6 text-slate-700" aria-hidden />
          <div>
            <h1 className="text-lg font-semibold tracking-tight">{appName}</h1>
            <p className="text-sm text-slate-500">API → {apiBase}</p>
          </div>
        </div>
      </header>
      <section className="mx-auto max-w-5xl px-6 py-10">
        <p className="text-slate-600">
          React + Vite + Tailwind + Recharts + Lucide are ready. Shared config
          loads from <code className="rounded bg-slate-200 px-1">.env.local</code>.
        </p>
      </section>
    </main>
  )
}

export default App
