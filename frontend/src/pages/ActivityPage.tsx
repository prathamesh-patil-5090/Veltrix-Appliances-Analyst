import {
  ChevronLeft,
  ChevronRight,
  Clock,
  Eye,
  FileText,
  Loader2,
  Quote,
  RotateCcw,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'

import {
  listActivity,
  type ActivityCitation,
  type ActivityPage,
  type ActivityTurn,
} from '../api/activity'
import type { AppRole } from '../api/client'
import { getDocumentContent, listDocuments, type DocumentContent, type DocStatus } from '../api/docs'
import { getErrorMessage, getErrorStatus } from '../api/errors'
import { AnalystAvatar } from '../components/chat/AnalystIdentity'
import { MarkdownBody, formatLatency } from '../components/chat/ChatMessageBubble'
import { AccessRestricted } from '../components/common/AccessRestricted'
import { RoleBadge } from '../components/common/RoleBadge'
import { useAuth } from '../context/AuthContext'

const PAGE_SIZE = 15

function formatWhen(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

function outcomeLabel(turn: ActivityTurn): string {
  if (turn.answer == null) return 'No reply'
  return turn.abstained ? 'Abstained' : 'Answered'
}

function outcomeClass(turn: ActivityTurn): string {
  if (turn.answer == null) return 'bg-slate-100 text-slate-600'
  return turn.abstained ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
}

export default function ActivityPage() {
  const { user: me } = useAuth()
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [debouncedQ, setDebouncedQ] = useState('')
  const [role, setRole] = useState<AppRole | ''>('')
  const [outcome, setOutcome] = useState<'answered' | 'abstained' | ''>('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [data, setData] = useState<ActivityPage | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [forbidden, setForbidden] = useState(false)
  const [loading, setLoading] = useState(true)
  const [reloadKey, setReloadKey] = useState(0)
  const [selected, setSelected] = useState<ActivityTurn | null>(null)

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQ(q.trim()), 300)
    return () => window.clearTimeout(timer)
  }, [q])

  useEffect(() => {
    setPage(1)
  }, [debouncedQ, role, outcome, start, end])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    listActivity({
      page,
      pageSize: PAGE_SIZE,
      q: debouncedQ,
      role,
      outcome,
      start,
      end,
    })
      .then((result) => {
        if (cancelled) return
        setData(result)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        if (getErrorStatus(err) === 403) setForbidden(true)
        else setError(getErrorMessage(err, 'Failed to load activity'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [page, debouncedQ, role, outcome, start, end, reloadKey])

  if (!me) return null
  if (forbidden) return <AccessRestricted />

  const total = data?.total ?? 0
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const from = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1
  const to = Math.min(page * PAGE_SIZE, total)

  function resetFilters() {
    setQ('')
    setDebouncedQ('')
    setRole('')
    setOutcome('')
    setStart('')
    setEnd('')
    setPage(1)
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Activity</h1>
          <p className="text-sm text-slate-500">
            Read-only record of what people ask the analyst and how it answers.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setReloadKey((key) => key + 1)}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <RotateCcw className="h-4 w-4" aria-hidden /> Refresh
        </button>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Turns" value={data?.turns ?? null} />
        <Stat label="Answered" value={data?.answered ?? null} tone="emerald" />
        <Stat label="Abstained" value={data?.abstained ?? null} tone="amber" />
      </div>

      <div className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 md:grid-cols-2 xl:grid-cols-6">
        <label className="block text-sm xl:col-span-2">
          <span className="mb-1 block font-medium text-slate-700">Search</span>
          <input
            value={q}
            onChange={(event) => setQ(event.target.value)}
            placeholder="Question, answer, name, or email"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-slate-500"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Asked as</span>
          <select
            value={role}
            onChange={(event) => setRole(event.target.value as AppRole | '')}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All roles</option>
            <option value="staff">Staff</option>
            <option value="leadership">Leadership</option>
          </select>
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">Outcome</span>
          <select
            value={outcome}
            onChange={(event) =>
              setOutcome(event.target.value as 'answered' | 'abstained' | '')
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All outcomes</option>
            <option value="answered">Answered</option>
            <option value="abstained">Abstained</option>
          </select>
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">From</span>
          <input
            type="date"
            value={start}
            onChange={(event) => setStart(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">To</span>
          <input
            type="date"
            value={end}
            onChange={(event) => setEnd(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
        </label>
        <div className="flex items-end xl:col-span-6">
          <button
            type="button"
            onClick={resetFilters}
            className="text-sm font-medium text-slate-500 hover:text-slate-900"
          >
            Reset filters
          </button>
        </div>
      </div>

      {error ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <table className="min-w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">When</th>
                <th className="px-4 py-3">Who</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Question</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3 text-center">View</th>
              </tr>
            </thead>
            <tbody>
              {loading && data === null ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                    <Loader2 className="mx-auto h-5 w-5 animate-spin" aria-hidden />
                    <span className="mt-2 block">Loading activity…</span>
                  </td>
                </tr>
              ) : data && data.items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                    No analyst turns match these filters.
                  </td>
                </tr>
              ) : (
                data?.items.map((turn) => (
                  <tr key={turn.id} className="border-b border-slate-100 last:border-0">
                    <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                      {formatWhen(turn.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-900">{turn.user_name}</p>
                      <p className="text-xs text-slate-500">{turn.user_email}</p>
                    </td>
                    <td className="px-4 py-3">
                      <RoleBadge role={turn.session_role} />
                    </td>
                    <td className="max-w-md px-4 py-3">
                      <p className="line-clamp-2 font-medium text-slate-900">{turn.question}</p>
                      <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">
                        {turn.answer ?? 'No reply recorded'}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${outcomeClass(turn)}`}
                      >
                        {outcomeLabel(turn)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <button
                        type="button"
                        onClick={() => setSelected(turn)}
                        aria-label={`View turn from ${turn.user_name}`}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                      >
                        <Eye className="h-4 w-4" aria-hidden />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
        <p>
          Showing {from}–{to} of {total}
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((current) => current - 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden /> Previous
          </button>
          <span className="tabular-nums">
            Page {page} of {pageCount}
          </span>
          <button
            type="button"
            disabled={page >= pageCount}
            onClick={() => setPage((current) => current + 1)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Next <ChevronRight className="h-4 w-4" aria-hidden />
          </button>
        </div>
      </div>

      {selected && <ActivityDetail turn={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}

function initials(name: string): string {
  return (
    name
      .split(' ')
      .map((part) => part[0])
      .filter(Boolean)
      .slice(0, 2)
      .join('')
      .toUpperCase() || '?'
  )
}

function isDocStatus(value: string): value is DocStatus {
  return value === 'final' || value === 'draft' || value === 'superseded'
}

function ActivityDetail({ turn, onClose }: { turn: ActivityTurn; onClose: () => void }) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null)
  const active = activeIndex == null ? null : turn.citations[activeIndex] ?? null

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        if (activeIndex != null) setActiveIndex(null)
        else onClose()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [activeIndex, onClose])

  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center bg-slate-900/50 p-3 backdrop-blur-[2px] sm:items-center sm:p-6">
      <button
        type="button"
        className="absolute inset-0 cursor-default"
        aria-label="Close details"
        onClick={onClose}
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="activity-detail-title"
        className={`relative z-10 flex h-[min(90vh,52rem)] w-full flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl ${
          active ? 'max-w-5xl' : 'max-w-2xl'
        }`}
      >
        <header className="flex items-start gap-3 border-b border-slate-100 bg-gradient-to-br from-slate-50 to-white px-5 py-4">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-slate-900 text-sm font-semibold text-white">
            {initials(turn.user_name)}
          </span>
          <div className="min-w-0 flex-1">
            <h2 id="activity-detail-title" className="truncate text-lg font-semibold text-slate-900">
              {turn.user_name}
            </h2>
            <p className="truncate text-sm text-slate-500">{turn.user_email}</p>
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              <RoleBadge role={turn.session_role} />
              <span
                className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${outcomeClass(turn)}`}
              >
                {outcomeLabel(turn)}
              </span>
              <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                <Clock className="h-3.5 w-3.5" aria-hidden />
                {formatWhen(turn.created_at)}
                {turn.latency_ms != null ? ` · ${formatLatency(turn.latency_ms)}` : ''}
              </span>
              {turn.has_chart && (
                <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                  Chart
                </span>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white hover:text-slate-700"
          >
            <X className="h-4 w-4" aria-hidden />
          </button>
        </header>

        <div className={`grid min-h-0 flex-1 ${active ? 'lg:grid-cols-[minmax(0,1.05fr)_minmax(18rem,0.95fr)]' : ''}`}>
          <div className="min-h-0 space-y-4 overflow-y-auto px-5 py-4">
            {turn.session_name && (
              <p className="text-xs text-slate-400">
                Session <span className="font-medium text-slate-600">{turn.session_name}</span>
              </p>
            )}

            <section className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3">
              <h3 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Question
              </h3>
              <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-slate-900">
                {turn.question}
              </p>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
              <div className="flex items-center gap-2">
                <AnalystAvatar />
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">V-Analyst</h3>
                  <p className="text-[11px] text-slate-400">Answer</p>
                </div>
              </div>
              <div className="mt-2 text-sm leading-relaxed text-slate-800">
                {turn.answer ? (
                  <MarkdownBody content={turn.answer} />
                ) : (
                  <p className="text-slate-500">No reply recorded.</p>
                )}
              </div>
            </section>

            <section>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                  Sources
                </h3>
                <span className="text-xs text-slate-400">
                  {turn.citations.length === 0
                    ? 'None cited'
                    : `${turn.citations.length} cited`}
                </span>
              </div>
              {turn.citations.length === 0 ? (
                <p className="rounded-xl border border-dashed border-slate-200 px-3 py-4 text-sm text-slate-500">
                  This reply did not cite a document.
                </p>
              ) : (
                <ul className="space-y-2">
                  {turn.citations.map((cite, index) => {
                    const open = activeIndex === index
                    const draft = cite.doc_status !== 'final'
                    return (
                      <li key={`${cite.filename}-${cite.section_label}-${index}`}>
                        <button
                          type="button"
                          onClick={() => setActiveIndex(open ? null : index)}
                          aria-expanded={open}
                          className={`flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition ${
                            open
                              ? 'border-slate-900 bg-slate-900 text-white'
                              : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50'
                          }`}
                        >
                          <span
                            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                              open ? 'bg-white/10' : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            <FileText className="h-4 w-4" aria-hidden />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-medium">{cite.filename}</span>
                            <span className={`block truncate text-xs ${open ? 'text-slate-300' : 'text-slate-500'}`}>
                              {cite.section_label || 'Document'}
                            </span>
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                              open
                                ? 'bg-white/15 text-white'
                                : draft
                                  ? 'bg-amber-100 text-amber-800'
                                  : 'bg-emerald-100 text-emerald-800'
                            }`}
                          >
                            {cite.doc_status}
                          </span>
                        </button>
                      </li>
                    )
                  })}
                </ul>
              )}
            </section>
          </div>

          {active && <SourcePane citation={active} onClose={() => setActiveIndex(null)} />}
        </div>
      </div>
    </div>
  )
}

function SourcePane({
  citation,
  onClose,
}: {
  citation: ActivityCitation
  onClose: () => void
}) {
  const [doc, setDoc] = useState<DocumentContent | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    setDoc(null)
    const status = isDocStatus(citation.doc_status) ? citation.doc_status : undefined
    listDocuments({ q: citation.filename, doc_status: status, page_size: 20 })
      .then(async (page) => {
        const match = page.items.find(
          (item) => item.filename === citation.filename && item.doc_status === citation.doc_status,
        )
        if (!match) return null
        return getDocumentContent(match.id)
      })
      .then((content) => {
        if (!cancelled) setDoc(content)
      })
      .catch((err) => {
        if (!cancelled) setError(getErrorMessage(err, 'Could not open this source'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [citation.filename, citation.section_label, citation.doc_status, citation.snippet])

  const needle = citation.snippet.trim().slice(0, 80)
  const matched =
    doc?.chunks.filter((chunk) => {
      const sameSection =
        Boolean(citation.section_label) &&
        Boolean(chunk.section_label) &&
        chunk.section_label === citation.section_label
      const containsExcerpt = needle.length > 12 && chunk.content.includes(needle.slice(0, 40))
      return sameSection || containsExcerpt
    }) ?? []
  const shown = matched.length > 0 ? matched : (doc?.chunks.slice(0, 2) ?? [])
  const showingFallback = doc != null && matched.length === 0 && shown.length > 0

  return (
    <aside className="flex min-h-0 flex-col border-t border-slate-200 bg-slate-50 lg:border-t-0 lg:border-l">
      <div className="flex items-start gap-2 border-b border-slate-200 px-4 py-3">
        <div className="min-w-0 flex-1">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Source</p>
          <p className="truncate text-sm font-semibold text-slate-900">{citation.filename}</p>
          <p className="truncate text-xs text-slate-500">{citation.section_label || 'Document'}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close source"
          className="rounded-lg p-1.5 text-slate-400 hover:bg-white hover:text-slate-700"
        >
          <X className="h-4 w-4" aria-hidden />
        </button>
      </div>
      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-3">
        <div className="rounded-xl border border-slate-200 bg-white p-3">
          <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            <Quote className="h-3.5 w-3.5" aria-hidden /> Cited excerpt
          </p>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
            {citation.snippet.trim() || 'No excerpt was stored for this citation.'}
          </p>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 text-sm text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Opening document…
          </div>
        ) : error ? (
          <p className="text-sm text-red-700">{error}</p>
        ) : shown.length > 0 ? (
          <>
            {showingFallback && (
              <p className="text-xs text-slate-500">
                The cited section could not be isolated. Showing the start of the document.
              </p>
            )}
            {shown.map((chunk) => (
            <div
              key={`${chunk.chunk_index}-${chunk.section_label ?? ''}`}
              className="rounded-xl border border-slate-200 bg-white p-3"
            >
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                {chunk.section_label || `Section ${chunk.chunk_index + 1}`}
              </p>
              <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-relaxed text-slate-800">
                {chunk.content}
              </pre>
            </div>
            ))}
          </>
        ) : (
          <p className="text-sm text-slate-500">The document file is no longer in the library.</p>
        )}
      </div>
    </aside>
  )
}

function Stat({
  label,
  value,
  tone = 'slate',
}: {
  label: string
  value: number | null
  tone?: 'slate' | 'emerald' | 'amber'
}) {
  const toneClass =
    tone === 'emerald'
      ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
      : tone === 'amber'
        ? 'border-amber-200 bg-amber-50 text-amber-800'
        : 'border-slate-200 bg-white text-slate-900'
  return (
    <div className={`rounded-xl border px-4 py-3 ${toneClass}`}>
      <p className="text-2xl font-semibold tabular-nums">{value ?? '—'}</p>
      <p className="text-sm font-medium">{label}</p>
    </div>
  )
}
