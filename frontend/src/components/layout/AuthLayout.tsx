import type { ReactNode } from 'react'

import { BrandLogo } from '../common/BrandLogo'

export function AuthLayout({
  title,
  subtitle,
  children,
}: {
  title: string
  subtitle?: string
  children: ReactNode
}) {
  const appName = import.meta.env.APP_NAME

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <BrandLogo size={48} alt={appName} />
          <p className="mt-3 text-sm font-semibold tracking-tight text-slate-900">
            {appName}
          </p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight text-slate-900">
            {title}
          </h1>
          {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          {children}
        </div>
      </div>
    </main>
  )
}
