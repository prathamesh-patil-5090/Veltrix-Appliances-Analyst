import { Info } from 'lucide-react'

import type { DataTrust } from '../../api/dashboard'

export function DataTrustBanner({ trust }: { trust: DataTrust }) {
  return (
    <div
      role="note"
      className="flex gap-3 rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900"
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <p>
        <span className="font-semibold">Data trust: </span>
        {trust.note}
      </p>
    </div>
  )
}
