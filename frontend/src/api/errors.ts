import { isAxiosError } from 'axios'

type ApiErrorBody = { detail?: unknown }

/** Turn an Axios/FastAPI error into a short user-facing message. */
export function getErrorMessage(
  err: unknown,
  fallback = 'Something went wrong',
): string {
  if (isAxiosError<ApiErrorBody>(err)) {
    if (!err.response) return 'Cannot reach the server. Is the API running?'
    if (err.response.status === 429) {
      return 'Too many requests. Please wait a moment and try again.'
    }
    const detail = err.response.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: unknown }
      if (typeof first?.msg === 'string') return first.msg
    }
  }
  return err instanceof Error ? err.message : fallback
}

export function getErrorStatus(err: unknown): number | null {
  return isAxiosError(err) ? (err.response?.status ?? null) : null
}
