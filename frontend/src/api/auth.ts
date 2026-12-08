/**
 * Auth helpers aligned with FastAPI cookie + memory token pattern.
 *
 * - Access JWT: React memory only via setAccessToken (never localStorage/sessionStorage)
 * - Refresh token: HttpOnly cookie set by the API (JS cannot read it)
 */
import apiClient, {
  clearAccessToken,
  refreshAccessSession,
  setAccessToken,
} from './client'

export type AuthUser = {
  id: string
  email: string
  full_name: string
  default_role: 'staff' | 'leadership'
  is_active: boolean
  is_superuser: boolean
  created_at: string
}

export type TokenResponse = {
  access_token: string
  token_type: string
  expires_in: number
  user: AuthUser
}

export async function loginWithPassword(
  email: string,
  password: string,
): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>(
    '/api/v1/auth/login/json',
    { email, password },
  )
  setAccessToken(data.access_token)
  return data
}

/**
 * Silently renew access token using the HttpOnly refresh cookie.
 * Shares the same single-flight lock as the axios 401 interceptor so a
 * hard refresh cannot rotate the cookie twice and trigger reuse detection.
 */
export async function refreshSession(): Promise<TokenResponse | null> {
  const data = await refreshAccessSession()
  return data as TokenResponse | null
}

export async function fetchCurrentUser(): Promise<AuthUser> {
  const { data } = await apiClient.get<AuthUser>('/api/v1/auth/me')
  return data
}

export async function updateProfile(
  fullName: string,
  email: string,
): Promise<AuthUser> {
  const { data } = await apiClient.patch<AuthUser>('/api/v1/auth/me', {
    full_name: fullName,
    email,
  })
  return data
}

/** Backend revokes all refresh tokens + bumps token_version on success. */
export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  await apiClient.post('/api/v1/auth/change-password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
}

/** Revoke current refresh cookie + clear in-memory access token. */
export async function logout(): Promise<void> {
  try {
    await apiClient.post('/api/v1/auth/logout')
  } finally {
    clearAccessToken()
  }
}

/** Revoke all refresh sessions + bump token_version server-side. */
export async function logoutAll(): Promise<void> {
  try {
    await apiClient.post('/api/v1/auth/logout-all')
  } finally {
    clearAccessToken()
  }
}
