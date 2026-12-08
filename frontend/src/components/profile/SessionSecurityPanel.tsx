import { LogOut, MonitorOff } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'

import { getErrorMessage } from '../../api/errors'

export function SessionSecurityPanel({
  onSignOut,
  onSignOutAll,
}: {
  onSignOut: () => Promise<void>
  onSignOutAll: () => Promise<void>
}) {
  const [busy, setBusy] = useState<'one' | 'all' | null>(null)

  async function run(kind: 'one' | 'all', action: () => Promise<void>) {
    setBusy(kind)
    try {
      await action()
    } catch (err) {
      toast.error(getErrorMessage(err, 'Sign out failed'))
      setBusy(null)
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="font-semibold">Session security</h2>
      <p className="text-sm text-slate-500">
        Sign out here, or revoke every session on all devices.
      </p>
      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => run('one', onSignOut)}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
        >
          <LogOut className="h-4 w-4" aria-hidden /> Sign out
        </button>
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => run('all', onSignOutAll)}
          className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-60"
        >
          <MonitorOff className="h-4 w-4" aria-hidden /> Sign out of all devices
        </button>
      </div>
    </section>
  )
}
