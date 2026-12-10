import { MessageSquare, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import type { ChatSession } from '../../api/chat'

export function ChatSessionsPanel({
  sessions,
  activeId,
  query,
  loading,
  loadingMore,
  hasMore,
  onQuery,
  onLoadMore,
  onSelect,
  onNew,
  onRename,
  onDelete,
}: {
  sessions: ChatSession[]
  activeId: string | null
  query: string
  loading: boolean
  loadingMore: boolean
  hasMore: boolean
  onQuery: (value: string) => void
  onLoadMore: () => void
  onSelect: (sessionId: string) => void
  onNew: () => void
  onRename: (sessionId: string, name: string) => void
  onDelete: (sessionId: string) => void
}) {
  const [editingId, setEditingId] = useState<string | null>(null)
  const [draft, setDraft] = useState('')
  const [confirmId, setConfirmId] = useState<string | null>(null)
  const listRef = useRef<HTMLElement>(null)
  const sentinelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const root = listRef.current
    const sentinel = sentinelRef.current
    if (!root || !sentinel || !hasMore) return
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) onLoadMore()
      },
      { root, rootMargin: '120px' },
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [hasMore, onLoadMore, sessions.length])

  return (
    <aside className="flex h-full w-[280px] shrink-0 flex-col border-r border-slate-200 bg-slate-50">
      <div className="p-3">
        <button
          type="button"
          onClick={onNew}
          className="flex w-full items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-[13px] font-medium text-slate-800 hover:bg-slate-100"
        >
          <Plus className="h-4 w-4" aria-hidden />
          New chat
        </button>
      </div>
      <div className="px-3 pb-2">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            value={query}
            onChange={(event) => onQuery(event.target.value)}
            placeholder="Search chats"
            className="w-full rounded-lg bg-white py-2 pr-3 pl-8 text-[13px] text-slate-800 outline-none ring-1 ring-slate-200 placeholder:text-slate-400 focus:ring-slate-400"
          />
        </div>
      </div>
      <p className="px-5 pt-2 pb-1 text-[11px] font-medium text-slate-400">Chats</p>
      <nav
        ref={listRef}
        className="min-h-0 flex-1 space-y-0.5 overflow-y-auto px-2 pb-4"
        aria-label="Chat history"
      >
        {loading && sessions.length === 0 && (
          <p className="px-3 py-2 text-[12px] text-slate-400">Loading…</p>
        )}
        {!loading && sessions.length === 0 && (
          <p className="px-3 py-2 text-[12px] text-slate-400">No chats yet</p>
        )}
        {sessions.map((session) => {
          const active = session.session_id === activeId
          const title = session.session_name || 'New chat'
          return (
            <div key={session.session_id} className="group">
              <div
                className={`flex items-center rounded-lg pr-1 ${
                  active ? 'bg-slate-200/80' : 'hover:bg-slate-100'
                }`}
              >
                {editingId === session.session_id ? (
                  <input
                    autoFocus
                    value={draft}
                    onChange={(event) => setDraft(event.target.value)}
                    onBlur={() => {
                      if (draft.trim()) onRename(session.session_id, draft.trim())
                      setEditingId(null)
                    }}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' && draft.trim()) {
                        onRename(session.session_id, draft.trim())
                        setEditingId(null)
                      }
                      if (event.key === 'Escape') setEditingId(null)
                    }}
                    className="m-1 min-w-0 flex-1 rounded-md bg-white px-2 py-1.5 text-[13px] outline-none ring-1 ring-slate-300"
                  />
                ) : (
                  <button
                    type="button"
                    onClick={() => onSelect(session.session_id)}
                    className="flex min-w-0 flex-1 items-center gap-2 px-3 py-2.5 text-left text-[13px] text-slate-700"
                  >
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden />
                    <span className="truncate">{title}</span>
                  </button>
                )}
                {editingId !== session.session_id && (
                  <div className="flex shrink-0 opacity-0 group-hover:opacity-100">
                    <button
                      type="button"
                      title="Rename"
                      onClick={() => {
                        setEditingId(session.session_id)
                        setDraft(title)
                      }}
                      className="rounded-md p-1.5 text-slate-400 hover:bg-white hover:text-slate-700"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      title="Delete"
                      onClick={() => setConfirmId(session.session_id)}
                      className="rounded-md p-1.5 text-slate-400 hover:bg-white hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )}
              </div>
              {confirmId === session.session_id && (
                <div className="mx-1 mt-1 mb-2 rounded-lg border border-slate-200 bg-white p-2.5">
                  <p className="mb-2 text-[11px] text-slate-500">Delete this chat?</p>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        onDelete(session.session_id)
                        setConfirmId(null)
                      }}
                      className="rounded-md bg-rose-600 px-2.5 py-1 text-[11px] font-semibold text-white"
                    >
                      Delete
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmId(null)}
                      className="rounded-md px-2.5 py-1 text-[11px] font-semibold text-slate-500 hover:bg-slate-100"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}
            </div>
          )
        })}
        {hasMore && <div ref={sentinelRef} className="h-1" aria-hidden />}
        {loadingMore && (
          <p className="px-3 py-2 text-center text-[12px] text-slate-400">Loading more…</p>
        )}
      </nav>
    </aside>
  )
}
