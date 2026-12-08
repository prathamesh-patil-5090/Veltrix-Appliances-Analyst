import { Loader2, X } from 'lucide-react'
import { useState } from 'react'

import { getErrorMessage } from '../../api/errors'
import { deleteUser, type UserRecord } from '../../api/users'

export function DeleteUserModal({
  user,
  onClose,
  onDeleted,
}: {
  user: UserRecord
  onClose: () => void
  onDeleted: () => void
}) {
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function confirm() {
    setSubmitting(true)
    setError(null)
    try {
      await deleteUser(user.id)
      onDeleted()
    } catch (err) {
      setError(getErrorMessage(err, 'Could not delete user'))
      setSubmitting(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-user-title"
      onKeyDown={(e) => e.key === 'Escape' && onClose()}
    >
      <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
        <div className="flex items-center justify-between">
          <h2 id="delete-user-title" className="text-lg font-semibold">
            Delete user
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
        <p className="mt-3 text-sm text-slate-600">
          Delete <span className="font-medium text-slate-900">{user.full_name}</span>{' '}
          ({user.email})? Their sessions and chat history go with the account.
          This cannot be undone.
        </p>
        {error && (
          <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2.5 text-sm text-red-700">
            {error}
          </p>
        )}
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={confirm}
            disabled={submitting}
            className="flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-60"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
            Delete
          </button>
        </div>
      </div>
    </div>
  )
}
