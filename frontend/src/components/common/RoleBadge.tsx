import { Shield, User } from 'lucide-react'

import type { AppRole } from '../../api/client'

export function RoleBadge({
  role,
  compact = false,
}: {
  role: AppRole
  compact?: boolean
}) {
  const leadership = role === 'leadership'
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1 rounded-full font-medium ${
        compact ? 'px-1.5 py-0 text-[10px]' : 'px-2.5 py-0.5 text-xs'
      } ${
        leadership
          ? 'bg-indigo-100 text-indigo-700'
          : 'bg-slate-100 text-slate-700'
      }`}
    >
      {leadership ? (
        <Shield className={compact ? 'h-2.5 w-2.5' : 'h-3 w-3'} aria-hidden />
      ) : (
        <User className={compact ? 'h-2.5 w-2.5' : 'h-3 w-3'} aria-hidden />
      )}
      {leadership ? 'Leadership' : 'Staff'}
    </span>
  )
}
