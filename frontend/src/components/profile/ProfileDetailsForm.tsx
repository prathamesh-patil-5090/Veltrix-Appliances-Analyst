import { Loader2 } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { toast } from 'sonner'

import type { AuthUser } from '../../api/auth'
import { getErrorMessage } from '../../api/errors'

export function ProfileDetailsForm({
  user,
  onSave,
}: {
  user: AuthUser
  onSave: (fullName: string, email: string) => Promise<AuthUser>
}) {
  const [fullName, setFullName] = useState(user.full_name)
  const [email, setEmail] = useState(user.email)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setFullName(user.full_name)
    setEmail(user.email)
  }, [user.full_name, user.email])

  const dirty =
    fullName.trim() !== user.full_name || email.trim().toLowerCase() !== user.email

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!fullName.trim()) {
      setError('Enter your full name.')
      return
    }
    if (!email.trim()) {
      setError('Enter your email.')
      return
    }
    if (!dirty) return

    setError(null)
    setSubmitting(true)
    try {
      await onSave(fullName.trim(), email.trim())
      toast.success('Profile updated.')
    } catch (err) {
      setError(getErrorMessage(err, 'Could not update profile'))
    } finally {
      setSubmitting(false)
    }
  }

  const input =
    'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-slate-500 focus:ring-2 focus:ring-slate-200'

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="font-semibold">Profile details</h2>
      <p className="text-sm text-slate-500">Update the name and email on your account.</p>

      <form onSubmit={handleSubmit} className="mt-4 space-y-3" noValidate>
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">
            {error}
          </p>
        )}
        <div>
          <label htmlFor="profile-name" className="mb-1 block text-sm font-medium text-slate-700">
            Full name
          </label>
          <input
            id="profile-name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            autoComplete="name"
            className={input}
          />
        </div>
        <div>
          <label htmlFor="profile-email" className="mb-1 block text-sm font-medium text-slate-700">
            Email
          </label>
          <input
            id="profile-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            className={input}
          />
        </div>
        <button
          type="submit"
          disabled={submitting || !dirty}
          className="flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
        >
          {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
          Save changes
        </button>
      </form>
    </section>
  )
}
