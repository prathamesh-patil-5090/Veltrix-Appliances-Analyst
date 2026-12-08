import { Loader2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { toast } from 'sonner'

import { changePassword } from '../../api/auth'
import { getErrorMessage } from '../../api/errors'

export function ChangePasswordForm({ onChanged }: { onChanged: () => void }) {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function validate(): string | null {
    if (!current) return 'Enter your current password.'
    if (next.length < 8) return 'New password must be at least 8 characters.'
    if (next.length > 128) return 'New password must be 128 characters or fewer.'
    if (next === current) return 'New password must be different from the current one.'
    if (next !== confirm) return 'New password and confirmation do not match.'
    return null
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const problem = validate()
    setError(problem)
    if (problem) return

    setSubmitting(true)
    try {
      await changePassword(current, next)
      toast.success('Password updated. Please sign in again.')
      onChanged()
    } catch (err) {
      setError(getErrorMessage(err, 'Could not change password'))
    } finally {
      setSubmitting(false)
    }
  }

  const input =
    'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-slate-500 focus:ring-2 focus:ring-slate-200'

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="font-semibold">Change password</h2>
      <p className="text-sm text-slate-500">
        You will be signed out on all devices after changing it.
      </p>

      <form onSubmit={handleSubmit} className="mt-4 space-y-3" noValidate>
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">
            {error}
          </p>
        )}
        <div>
          <label htmlFor="current-password" className="mb-1 block text-sm font-medium text-slate-700">
            Current password
          </label>
          <input
            id="current-password"
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            className={input}
          />
        </div>
        <div>
          <label htmlFor="new-password" className="mb-1 block text-sm font-medium text-slate-700">
            New password
          </label>
          <input
            id="new-password"
            type="password"
            autoComplete="new-password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            className={input}
          />
        </div>
        <div>
          <label htmlFor="confirm-password" className="mb-1 block text-sm font-medium text-slate-700">
            Confirm new password
          </label>
          <input
            id="confirm-password"
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            className={input}
          />
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
        >
          {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
          Update password
        </button>
      </form>
    </section>
  )
}
