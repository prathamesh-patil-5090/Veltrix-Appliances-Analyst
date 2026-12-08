import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import { setRequestContext, type AppRole } from '../api/client'
import { useAuth } from './AuthContext'

/**
 * UI role + chat session — held in React memory only.
 * Do not persist tokens or session IDs in localStorage/sessionStorage.
 * FastAPI must authorize; the client role is a view preference, never a trust boundary.
 */
type RoleContextValue = {
  activeRole: AppRole
  sessionId: string | null
  /** Whether this account may view as leadership (server still enforces access). */
  canUseLeadership: boolean
  setActiveRole: (role: AppRole) => void
  setSessionId: (id: string | null) => void
  clearSession: () => void
}

const RoleContext = createContext<RoleContextValue | null>(null)

export function RoleProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()

  const canUseLeadership =
    user?.default_role === 'leadership' || user?.is_superuser === true

  const [activeRole, setActiveRoleState] = useState<AppRole>('staff')
  const [sessionId, setSessionIdState] = useState<string | null>(null)

  // Reset view role + chat context whenever the signed-in account changes.
  useEffect(() => {
    setActiveRoleState(user?.default_role ?? 'staff')
    setSessionIdState(null)
  }, [user?.id, user?.default_role])

  useEffect(() => {
    setRequestContext({ role: activeRole, sessionId })
  }, [activeRole, sessionId])

  const setActiveRole = useCallback(
    (role: AppRole) => {
      if (role === activeRole) return
      if (role === 'leadership' && !canUseLeadership) return
      setActiveRoleState(role)
      // Drop chat context on switch so restricted content never carries over.
      setSessionIdState(null)
    },
    [activeRole, canUseLeadership],
  )

  const setSessionId = useCallback((id: string | null) => {
    setSessionIdState(id)
  }, [])

  const clearSession = useCallback(() => {
    setSessionIdState(null)
  }, [])

  const value = useMemo(
    () => ({
      activeRole,
      sessionId,
      canUseLeadership,
      setActiveRole,
      setSessionId,
      clearSession,
    }),
    [
      activeRole,
      sessionId,
      canUseLeadership,
      setActiveRole,
      setSessionId,
      clearSession,
    ],
  )

  return <RoleContext.Provider value={value}>{children}</RoleContext.Provider>
}

export function useRole(): RoleContextValue {
  const ctx = useContext(RoleContext)
  if (!ctx) {
    throw new Error('useRole must be used within a RoleProvider')
  }
  return ctx
}
