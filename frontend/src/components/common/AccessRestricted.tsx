import { ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'

export function AccessRestricted({
  message = 'This page is only available to leadership accounts.',
}: {
  message?: string
}) {
  return (
    <div className="mx-auto max-w-md rounded-xl border border-amber-200 bg-amber-50 p-8 text-center">
      <ShieldAlert className="mx-auto h-10 w-10 text-amber-600" aria-hidden />
      <h2 className="mt-3 text-lg font-semibold text-amber-900">
        403 · Access restricted
      </h2>
      <p className="mt-1 text-sm text-amber-800">{message}</p>
      <Link
        to="/dashboard"
        className="mt-4 inline-block rounded-lg bg-amber-600 px-4 py-2 text-sm font-medium text-white hover:bg-amber-700"
      >
        Back to dashboard
      </Link>
    </div>
  )
}
