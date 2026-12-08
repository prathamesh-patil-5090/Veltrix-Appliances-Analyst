import { Loader2 } from 'lucide-react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext'
import { useRole } from '../../context/RoleContext'
import { AccessRestricted } from '../common/AccessRestricted'

function FullPageSpinner() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50">
      <Loader2 className="h-6 w-6 animate-spin text-slate-500" aria-label="Loading" />
    </div>
  )
}

/** Requires a signed-in user; waits for the silent cookie refresh on load. */
export function ProtectedRoute() {
  const { status } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <FullPageSpinner />
  if (status !== 'authenticated') {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <Outlet />
}

/**
 * UI guard only. FastAPI enforces the same rule server-side, so this
 * just avoids showing pages the API would reject with 403.
 */
export function LeadershipRoute() {
  const { canUseLeadership } = useRole()

  if (!canUseLeadership) {
    return <AccessRestricted />
  }
  return <Outlet />
}
