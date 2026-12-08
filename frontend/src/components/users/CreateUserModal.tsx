import { Loader2, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import type { AppRole } from '../../api/client'
import { getErrorMessage } from '../../api/errors'
import { createUser, type UserRecord } from '../../api/users'

export function CreateUserModal({
  onClose,
  onCreated,
}: {
  onClose: () => void
  onCreated: (user: UserRecord) => void
}) {
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<AppRole>('staff')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!fullName.trim() || !email.trim()) {
      setError('Name and email are required.')
      return
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    setError(null)
    setSubmitting(true)
    try {
      const user = await createUser({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        default_role: role,
      })
      onCreated(user)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not create user'))
    } finally {
      setSubmitting(false)
    }
  }

  const input =
    'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-slate-500 focus:ring-2 focus:ring-slate-200'

  return (
    <div
      className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-user-title"
      onKeyDown={(e) => e.key === 'Escape' && onClose()}
    >
      <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
        <div className="flex items-center justify-between">
          <h2 id="create-user-title" className="text-lg font-semibold">
            Create user
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded p-1 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3" noValidate>
          {error && (
            <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">
              {error}
            </p>
          )}
          <div>
            <label htmlFor="cu-name" className="mb-1 block text-sm font-medium text-slate-700">
              Full name
            </label>
            <input
              id="cu-name"
              autoFocus
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className={input}
            />
          </div>
          <div>
            <label htmlFor="cu-email" className="mb-1 block text-sm font-medium text-slate-700">
              Email
            </label>
            <input
              id="cu-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={input}
            />
          </div>
          <div>
            <label htmlFor="cu-password" className="mb-1 block text-sm font-medium text-slate-700">
              Temporary password
            </label>
            <input
              id="cu-password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={input}
            />
          </div>
          <div>
            <label htmlFor="cu-role" className="mb-1 block text-sm font-medium text-slate-700">
              Role
            </label>
            <select
              id="cu-role"
              value={role}
              onChange={(e) => setRole(e.target.value as AppRole)}
              className={input}
            >
              <option value="staff">Staff</option>
              <option value="leadership">Leadership</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
              Create
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
