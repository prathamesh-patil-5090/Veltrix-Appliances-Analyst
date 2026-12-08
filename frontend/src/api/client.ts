import axios, {
  type AxiosError,
  type AxiosInstance,
  type InternalAxiosRequestConfig,
} from 'axios'

export type AppRole = 'staff' | 'leadership'

type RetryConfig = InternalAxiosRequestConfig & { _retry?: boolean }

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') ||
  'http://127.0.0.1:8000'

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

let refreshPromise: Promise<string | null> | null = null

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

async function refreshAccessToken(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = refreshClient
      .post<{ access_token: string }>('/api/v1/auth/refresh')
      .then((res) => {
        const token = res.data.access_token
        setAccessToken(token)
        return token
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
    const token = await refreshAccessToken()
    if (!token) {
      return Promise.reject(error)
    }

    original.headers.set('Authorization', `Bearer ${token}`)
    return apiClient.request(original)
  },
)

export default apiClient
