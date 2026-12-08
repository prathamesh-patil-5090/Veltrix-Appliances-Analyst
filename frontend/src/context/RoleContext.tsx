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

/**
 * UI role + chat session — held in React memory only.
 * Do not persist tokens or session IDs in localStorage/sessionStorage.
 * FastAPI must authorize; client role is never a trust boundary.
 */
type RoleContextValue = {
  activeRole: AppRole
  sessionId: string | null
  setActiveRole: (role: AppRole) => void
  setSessionId: (id: string | null) => void
  clearSession: () => void
}

const RoleContext = createContext<RoleContextValue | null>(null)

export function RoleProvider({
  children,
  initialRole = 'staff',
  initialSessionId = null,
}: {
  children: ReactNode
  initialRole?: AppRole
  initialSessionId?: string | null
}) {
  const [activeRole, setActiveRoleState] = useState<AppRole>(initialRole)
  const [sessionId, setSessionIdState] = useState<string | null>(
    initialSessionId,
  )

  useEffect(() => {
    setRequestContext({ role: activeRole, sessionId })
  }, [activeRole, sessionId])

  const setActiveRole = useCallback((role: AppRole) => {
    setActiveRoleState(role)
  }, [])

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
      setActiveRole,
      setSessionId,
      clearSession,
    }),
    [activeRole, sessionId, setActiveRole, setSessionId, clearSession],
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
