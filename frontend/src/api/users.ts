import type { AuthUser } from './auth'
import apiClient, { type AppRole } from './client'

export type UserRecord = AuthUser

export type CreateUserPayload = {
  email: string
  password: string
  full_name: string
  default_role: AppRole
}

export type UserPage = {
  items: UserRecord[]
  total: number
  page: number
  page_size: number
}

/** Fields accepted by the UserUpdate model. Omit password to leave it unchanged. */
export type UpdateUserPayload = {
  email?: string
  full_name?: string
  default_role?: AppRole
  is_active?: boolean
  password?: string
}

export async function listUsers(params: {
  page: number
  pageSize: number
}): Promise<UserPage> {
  const { data } = await apiClient.get<UserPage>('/api/v1/users', {
    params: {
      page: params.page,
      page_size: params.pageSize,
    },
  })
  return data
}

export async function updateUser(
  userId: string,
  payload: UpdateUserPayload,
): Promise<UserRecord> {
  const { data } = await apiClient.patch<UserRecord>(
    `/api/v1/users/${userId}`,
    payload,
  )
  return data
}

export async function deleteUser(userId: string): Promise<void> {
  await apiClient.delete(`/api/v1/users/${userId}`)
}

/** Superuser only (enforced by FastAPI). */
export async function createUser(
  payload: CreateUserPayload,
): Promise<UserRecord> {
  const { data } = await apiClient.post<UserRecord>(
    '/api/v1/auth/register',
    payload,
  )
  return data
}
