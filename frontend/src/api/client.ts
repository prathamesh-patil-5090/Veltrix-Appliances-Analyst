import axios, {
  type AxiosError,
  type AxiosInstance,
  type InternalAxiosRequestConfig,
} from 'axios'

export type AppRole = 'staff' | 'leadership'

type RetryConfig = InternalAxiosRequestConfig & { _retry?: boolean }

type RefreshPayload = {
  access_token: string
  token_type?: string
  expires_in?: number
  user?: unknown
}

/**
 * Empty string = same-origin (Vite proxies /api → FastAPI).
 * Do not fall back with `||` — an intentional empty base must stay empty,
 * otherwise localhost → 127.0.0.1 becomes cross-site and Lax cookies vanish.
 */
const rawBase = import.meta.env.VITE_API_BASE_URL
const API_BASE_URL =
  typeof rawBase === 'string' ? rawBase.replace(/\/$/, '') : ''

/**
 * Access token stays in module memory only.
 * Never write JWTs / refresh tokens / session IDs to localStorage or sessionStorage.
 * Refresh token is an HttpOnly cookie set by FastAPI.
 */
let accessToken: string | null = null

/**
 * UI request context only — server must re-check role/session.
 * X-Role is a hint for demos; authorization is enforced in FastAPI.
 */
let activeRole: AppRole | null = null
let sessionId: string | null = null

/** One shared in-flight refresh — rotation + reuse detection forbids parallel POSTs. */
let refreshPromise: Promise<RefreshPayload | null> | null = null

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string | null): void {
  accessToken = token
}

export function clearAccessToken(): void {
  accessToken = null
}

export function setRequestContext(ctx: {
  role?: AppRole | null
  sessionId?: string | null
}): void {
  if ('role' in ctx) activeRole = ctx.role ?? null
  if ('sessionId' in ctx) sessionId = ctx.sessionId ?? null
}

export function getRequestContext(): {
  role: AppRole | null
  sessionId: string | null
} {
  return { role: activeRole, sessionId }
}

/** Cookie-only refresh helper — avoids recursive auth interceptors. */
const refreshClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    Accept: 'application/json',
  },
})

export const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    Accept: 'application/json',
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (config.data instanceof FormData) {
    config.headers.delete('Content-Type')
  }
  if (accessToken) {
    config.headers.set('Authorization', `Bearer ${accessToken}`)
  }
  if (activeRole) {
    config.headers.set('X-Role', activeRole)
  }
  if (sessionId) {
    config.headers.set('X-Session-ID', sessionId)
  }
  return config
})

/**
 * Rotate the refresh cookie and store the new access token.
 * Used by AuthProvider bootstrap and by the 401 response interceptor.
 */
export function refreshAccessSession(): Promise<RefreshPayload | null> {
  if (!refreshPromise) {
    refreshPromise = refreshClient
      .post<RefreshPayload>('/api/v1/auth/refresh')
      .then((res) => {
        setAccessToken(res.data.access_token)
        return res.data
      })
      .catch(() => {
        clearAccessToken()
        return null
      })
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as RetryConfig | undefined
    const url = original?.url ?? ''

    if (
      !original ||
      error.response?.status !== 401 ||
      original._retry ||
      url.includes('/api/v1/auth/login') ||
      url.includes('/api/v1/auth/refresh')
    ) {
      return Promise.reject(error)
    }

    original._retry = true
    const tokens = await refreshAccessSession()
    if (!tokens?.access_token) {
      return Promise.reject(error)
    }

    original.headers.set('Authorization', `Bearer ${tokens.access_token}`)
    return apiClient.request(original)
  },
)

export default apiClient
