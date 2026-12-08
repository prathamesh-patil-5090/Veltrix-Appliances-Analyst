import { CheckCircle2 } from 'lucide-react'

import type { AuthUser } from '../../api/auth'
import { RoleBadge } from '../common/RoleBadge'

export function ProfileHeaderCard({ user }: { user: AuthUser }) {
  const initials = user.full_name
    .split(' ')
    .map((p) => p[0])
    .filter(Boolean)
    .slice(0, 2)
    .join('')
    .toUpperCase()

  return (
    <section className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-slate-900 text-lg font-semibold text-white">
        {initials || '?'}
      </div>
      <div className="min-w-0 flex-1">
        <h2 className="truncate text-lg font-semibold">{user.full_name}</h2>
        <p className="truncate text-sm text-slate-500">{user.email}</p>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <RoleBadge role={user.default_role} />
          {user.is_superuser && (
            <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-700">
              Admin
            </span>
          )}
        </div>
      </div>
      <div className="flex items-center gap-1.5 text-sm text-emerald-600">
        <CheckCircle2 className="h-4 w-4" aria-hidden />
        Session active
      </div>
    </section>
  )
}
