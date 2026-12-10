import { useState } from 'react'

import type { Citation } from '../../api/chat'

export function CitationBadge({ citation }: { citation: Citation }) {
  const [open, setOpen] = useState(false)
  const draft = citation.doc_status !== 'final'
  return (
    <div className="max-w-full">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-left text-xs text-slate-700 hover:border-slate-300 hover:bg-slate-50"
        aria-expanded={open}
      >
        <span className="truncate font-medium">{citation.filename}</span>
        {citation.section_label && (
          <span className="truncate text-slate-400">• {citation.section_label}</span>
        )}
        <span
          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
            draft ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
          }`}
        >
          {citation.doc_status}
        </span>
      </button>
      {open && (
        <p className="mt-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs leading-relaxed text-slate-600">
          {citation.snippet}
        </p>
      )}
    </div>
  )
}
