import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import {
  fetchCurrentUser,
  loginWithPassword,
  logout as apiLogout,
  logoutAll as apiLogoutAll,
  refreshSession,
  updateProfile as apiUpdateProfile,
  type AuthUser,
} from '../api/auth'
import { clearAccessToken, getAccessToken } from '../api/client'

type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

type AuthContextValue = {
  status: AuthStatus
  user: AuthUser | null
  isAuthenticated: boolean
  login: (email: string, password: string) => Promise<AuthUser>
  updateProfile: (fullName: string, email: string) => Promise<AuthUser>
  logout: () => Promise<void>
  logoutAll: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<AuthUser | null>(null)

  useEffect(() => {
    let cancelled = false

    async function bootstrap() {
      const tokens = await refreshSession()
      if (cancelled) return

      if (!tokens) {
        setUser(null)
        setStatus('anonymous')
        return
      }

      try {
        const me = await fetchCurrentUser()
        if (cancelled) return
        setUser(me)
        setStatus('authenticated')
      } catch {
        if (cancelled) return
        clearAccessToken()
        setUser(null)
        setStatus('anonymous')
      }
    }

    void bootstrap()
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await loginWithPassword(email, password)
    setUser(tokens.user)
    setStatus('authenticated')
    return tokens.user
  }, [])

  const updateProfile = useCallback(async (fullName: string, email: string) => {
    const updated = await apiUpdateProfile(fullName, email)
    setUser(updated)
    return updated
  }, [])

  const logout = useCallback(async () => {
    await apiLogout()
    setUser(null)
    setStatus('anonymous')
  }, [])

  const logoutAll = useCallback(async () => {
    await apiLogoutAll()
    setUser(null)
    setStatus('anonymous')
  }, [])

  const value = useMemo(
    () => ({
      status,
      user,
      isAuthenticated: status === 'authenticated' && Boolean(getAccessToken()),
      login,
      updateProfile,
      logout,
      logoutAll,
    }),
    [status, user, login, updateProfile, logout, logoutAll],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
