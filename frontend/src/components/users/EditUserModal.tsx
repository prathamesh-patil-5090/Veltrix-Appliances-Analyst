import { Loader2, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import type { AppRole } from '../../api/client'
import { getErrorMessage } from '../../api/errors'
import { updateUser, type UpdateUserPayload, type UserRecord } from '../../api/users'

export function EditUserModal({
  user,
  isSelf,
  onClose,
  onSaved,
}: {
  user: UserRecord
  isSelf: boolean
  onClose: () => void
  onSaved: (user: UserRecord) => void
}) {
  const [fullName, setFullName] = useState(user.full_name)
  const [email, setEmail] = useState(user.email)
  const [role, setRole] = useState<AppRole>(user.default_role)
  const [isActive, setIsActive] = useState(user.is_active)
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!fullName.trim() || !email.trim()) {
      setError('Name and email are required.')
      return
    }
    if (password && password.length < 8) {
      setError('New password must be at least 8 characters, or leave it blank.')
      return
    }

    const payload: UpdateUserPayload = {
      full_name: fullName.trim(),
      email: email.trim(),
      default_role: role,
      is_active: isActive,
    }
    if (password) payload.password = password

    setError(null)
    setSubmitting(true)
    try {
      const updated = await updateUser(user.id, payload)
      onSaved(updated)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not update user'))
    } finally {
      setSubmitting(false)
    }
  }

  const input =
    'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-slate-500 focus:ring-2 focus:ring-slate-200 disabled:bg-slate-50 disabled:text-slate-500'

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-user-title"
      onKeyDown={(e) => e.key === 'Escape' && onClose()}
    >
      <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
        <div className="flex items-center justify-between">
          <h2 id="edit-user-title" className="text-lg font-semibold">
            Edit user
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
            <label htmlFor="eu-name" className="mb-1 block text-sm font-medium text-slate-700">
              Full name
            </label>
            <input
              id="eu-name"
              autoFocus
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className={input}
            />
          </div>
          <div>
            <label htmlFor="eu-email" className="mb-1 block text-sm font-medium text-slate-700">
              Email
            </label>
            <input
              id="eu-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={input}
            />
          </div>
          <div>
            <label htmlFor="eu-role" className="mb-1 block text-sm font-medium text-slate-700">
              Role
            </label>
            <select
              id="eu-role"
              value={role}
              disabled={isSelf}
              onChange={(e) => setRole(e.target.value as AppRole)}
              className={input}
            >
              <option value="staff">Staff</option>
              <option value="leadership">Leadership</option>
            </select>
            {isSelf && (
              <p className="mt-1 text-xs text-slate-500">You cannot change your own role.</p>
            )}
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={isActive}
              disabled={isSelf}
              onChange={(e) => setIsActive(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300"
            />
            Active account
          </label>
          <div>
            <label htmlFor="eu-password" className="mb-1 block text-sm font-medium text-slate-700">
              New password
            </label>
            <input
              id="eu-password"
              type="password"
              autoComplete="new-password"
              value={password}
              placeholder="Leave blank to keep the current password"
              onChange={(e) => setPassword(e.target.value)}
              className={input}
            />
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
              Save
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
