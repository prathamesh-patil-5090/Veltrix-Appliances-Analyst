import { Download, Loader2, MessageSquare, PanelLeft } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'

import {
  askAnalystStream,
  createChatSession,
  deleteChatSession,
  editChatQuestion,
  exportChatSession,
  getChatSession,
  listChatSessions,
  regenerateChatAnswer,
  renameChatSession,
  type ChatMessage,
  type ChatSession,
} from '../api/chat'
import { getErrorMessage } from '../api/errors'
import { ChatComposer } from '../components/chat/ChatComposer'
import { ANALYST_NAME, AnalystAvatar } from '../components/chat/AnalystIdentity'
import { AssistantMessage, MarkdownBody, UserMessage } from '../components/chat/ChatMessageBubble'
import { ChatSessionsPanel } from '../components/chat/ChatSessionsPanel'
import { RoleBadge } from '../components/common/RoleBadge'
import { useRole } from '../context/RoleContext'

const CHAT_SIDEBAR_OPEN_KEY = 'veltrix.chat.sidebar.open'
const SESSION_PAGE_SIZE = 20

const STARTERS = [
  'What was Q2 net revenue, and how did it grow versus restated Q1?',
  'What drove the increase in Q2 service complaints?',
  'Compare regional Q2 revenue and chart it against the other regions.',
  'What is the status of the East warehouse strategy?',
]

export default function ChatPage() {
  const { activeRole, setSessionId } = useRole()
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [sessionsLoading, setSessionsLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  const [query, setQuery] = useState('')
  const pageRef = useRef(1)
  const hasMoreRef = useRef(false)
  const loadingMoreRef = useRef(false)
  const loadGen = useRef(0)
  const [sidebarOpen, setSidebarOpen] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem(CHAT_SIDEBAR_OPEN_KEY)
      return saved === null ? true : saved === 'true'
    } catch {
      return true
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(CHAT_SIDEBAR_OPEN_KEY, String(sidebarOpen))
    } catch {
      // Ignore storage errors
    }
  }, [sidebarOpen])
  const [sessionId, setLocalSessionId] = useState<string | null>(null)
  const [title, setTitle] = useState('New chat')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState(false)
  const [thinking, setThinking] = useState(false)
  const [statusLabel, setStatusLabel] = useState('Searching company documents…')
  const [streamingText, setStreamingText] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [banner, setBanner] = useState<string | null>(null)
  const previousRole = useRef(activeRole)
  const scroller = useRef<HTMLDivElement>(null)

  const loadSessions = useCallback(
    async (mode: 'reset' | 'more') => {
      if (mode === 'more' && (loadingMoreRef.current || !hasMoreRef.current)) return
      const generation = mode === 'reset' ? ++loadGen.current : loadGen.current
      const nextPage = mode === 'reset' ? 1 : pageRef.current + 1
      if (mode === 'reset') setSessionsLoading(true)
      else {
        loadingMoreRef.current = true
        setLoadingMore(true)
      }
      try {
        const page = await listChatSessions({
          role: activeRole,
          page: nextPage,
          page_size: SESSION_PAGE_SIZE,
          q: query || undefined,
        })
        if (generation !== loadGen.current) return
        pageRef.current = page.page
        const more = page.page < page.total_pages
        hasMoreRef.current = more
        setHasMore(more)
        setSessions((current) => {
          if (mode === 'reset') return page.items
          const seen = new Set(current.map((session) => session.session_id))
          return [...current, ...page.items.filter((session) => !seen.has(session.session_id))]
        })
      } catch (err) {
        if (generation === loadGen.current) {
          setError(getErrorMessage(err, 'Could not load chats'))
        }
      } finally {
        if (generation === loadGen.current) {
          loadingMoreRef.current = false
          setSessionsLoading(false)
          setLoadingMore(false)
        }
      }
    },
    [activeRole, query],
  )

  const refreshSessions = useCallback(() => loadSessions('reset'), [loadSessions])

  const loadMoreSessions = useCallback(() => {
    void loadSessions('more')
  }, [loadSessions])

  useEffect(() => {
    const handle = window.setTimeout(() => void refreshSessions(), 200)
    return () => window.clearTimeout(handle)
  }, [refreshSessions])

  useEffect(() => {
    if (previousRole.current !== activeRole) {
      setBanner(`Started a fresh ${activeRole} session. Earlier answers stay in the previous role.`)
      setLocalSessionId(null)
      setSessionId(null)
      setMessages([])
      setTitle('New chat')
      previousRole.current = activeRole
    }
  }, [activeRole, setSessionId])

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight })
  }, [messages, pending])

  function openNew() {
    setLocalSessionId(null)
    setSessionId(null)
    setMessages([])
    setTitle('New chat')
    setError(null)
    setBanner(null)
  }

  async function openSession(id: string) {
    setError(null)
    setPending(true)
    try {
      const detail = await getChatSession(id)
      setLocalSessionId(detail.session_id)
      setSessionId(detail.session_id)
      setTitle(detail.session_name || 'New chat')
      setMessages(detail.messages ?? [])
    } catch (err) {
      setError(getErrorMessage(err, 'Could not open that chat'))
    } finally {
      setPending(false)
    }
  }

  async function ensureSession(): Promise<string> {
    if (sessionId) return sessionId
    const created = await createChatSession(activeRole)
    setLocalSessionId(created.session_id)
    setSessionId(created.session_id)
    return created.session_id
  }

  async function submit(question: string) {
    const text = question.trim()
    if (!text || pending) return
    setError(null)
    setBanner(null)
    setDraft('')
    const now = new Date().toISOString()
    setMessages((prev) => [
      ...prev,
      {
        id: `local-${now}`,
        turn_index: prev.length,
        sender_role: 'user',
        content: text,
        latency_ms: null,
        abstained: false,
        chart: null,
        citations: [],
        created_at: now,
      },
    ])
    setPending(true)
    setThinking(true)
    setStatusLabel('Searching company documents…')
    setStreamingText('')
    try {
      const id = await ensureSession()
      const result = await askAnalystStream(id, text, activeRole, {
        onStatus: (_step, label) => {
          if (label) setStatusLabel(label)
        },
        onDelta: (chunk) => {
          setStreamingText((prev) => prev + chunk)
          if (scroller.current) {
            scroller.current.scrollTop = scroller.current.scrollHeight
          }
        },
      })
      if (!sessionId) setTitle(text.slice(0, 80))
      setThinking(false)
      setStreamingText('')
      setMessages((prev) => [
        ...prev.filter((item) => item.id !== `local-${now}`),
        {
          id: `user-${result.message_id}`,
          turn_index: prev.length,
          sender_role: 'user',
          content: text,
          latency_ms: null,
          abstained: false,
          chart: null,
          citations: [],
          created_at: now,
        },
        {
          id: result.message_id,
          turn_index: prev.length + 1,
          sender_role: 'assistant',
          content: result.answer,
          latency_ms: result.latency_ms,
          abstained: result.abstained,
          chart: result.chart,
          citations: result.citations,
          created_at: new Date().toISOString(),
        },
      ])
      const detail = await getChatSession(id)
      setMessages(detail.messages ?? [])
      setTitle(detail.session_name || text.slice(0, 80))
      await refreshSessions()
    } catch (err) {
      setError(getErrorMessage(err, 'The analyst could not answer that'))
    } finally {
      setPending(false)
      setThinking(false)
      setStreamingText('')
    }
  }

  async function onEdit(messageId: string, question: string) {
    if (!sessionId || pending) return
    setPending(true)
    setError(null)
    try {
      const detail = await editChatQuestion(sessionId, messageId, question, activeRole)
      setMessages(detail.messages ?? [])
      setTitle(detail.session_name || title)
      await refreshSessions()
    } catch (err) {
      setError(getErrorMessage(err, 'Could not edit that message'))
    } finally {
      setPending(false)
    }
  }

  async function onRegenerate(messageId: string) {
    if (!sessionId || pending) return
    setPending(true)
    setError(null)
    try {
      const detail = await regenerateChatAnswer(sessionId, messageId, activeRole)
      setMessages(detail.messages ?? [])
    } catch (err) {
      setError(getErrorMessage(err, 'Could not regenerate that answer'))
    } finally {
      setPending(false)
    }
  }

  async function onRename(id: string, name: string) {
    try {
      const updated = await renameChatSession(id, name)
      setSessions((prev) => prev.map((item) => (item.session_id === id ? { ...item, ...updated } : item)))
      if (id === sessionId) setTitle(updated.session_name || name)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not rename that chat'))
    }
  }

  async function onDelete(id: string) {
    try {
      await deleteChatSession(id)
      setSessions((prev) => prev.filter((item) => item.session_id !== id))
      if (id === sessionId) openNew()
    } catch (err) {
      setError(getErrorMessage(err, 'Could not delete that chat'))
    }
  }

  async function onExport() {
    if (!sessionId) return
    try {
      const blob = await exportChatSession(sessionId)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `${title || 'veltrix-analyst'}.xlsx`
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not export this session'))
    }
  }

  const hasAssistant = messages.some((message) => message.sender_role === 'assistant')

  return (
    <div className="-mx-6 -my-6 flex h-screen lg:-mx-8">
      {sidebarOpen && (
        <ChatSessionsPanel
          sessions={sessions}
          activeId={sessionId}
          query={query}
          loading={sessionsLoading}
          loadingMore={loadingMore}
          hasMore={hasMore}
          onQuery={setQuery}
          onLoadMore={loadMoreSessions}
          onSelect={(id) => void openSession(id)}
          onNew={openNew}
          onRename={(id, name) => void onRename(id, name)}
          onDelete={(id) => void onDelete(id)}
        />
      )}
      <section className="flex min-w-0 flex-1 flex-col bg-white">
        <header className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setSidebarOpen((open) => !open)}
              className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-800"
              aria-label={sidebarOpen ? 'Close sidebar' : 'Open sidebar'}
            >
              <PanelLeft className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="truncate text-[15px] font-semibold text-slate-900">{title}</h1>
                <span className="hidden rounded-full bg-slate-100 px-2 py-0.5 text-[9px] font-semibold tracking-wide text-slate-500 uppercase sm:inline">
                  Chat
                </span>
              </div>
              <p className="truncate text-[12px] text-slate-400">Ask {ANALYST_NAME}</p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <RoleBadge role={activeRole} />
            <button
              type="button"
              onClick={() => void onExport()}
              disabled={!hasAssistant}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              <Download className="h-4 w-4" />
              Export
            </button>
          </div>
        </header>

        {banner && (
          <p className="border-b border-indigo-100 bg-indigo-50 px-4 py-2 text-sm text-indigo-900">{banner}</p>
        )}
        {error && (
          <p role="alert" className="border-b border-red-100 bg-red-50 px-4 py-2 text-sm text-red-700">
            {error}
          </p>
        )}

        <div ref={scroller} className="min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-6">
            {messages.length === 0 && !pending && (
              <div className="pt-10 text-center">
                <MessageSquare className="mx-auto h-8 w-8 text-slate-300" />
                <p className="mt-3 text-sm text-slate-500">
                  Ask about revenue, complaints, regions, or warehouse plans.
                </p>
                <div className="mt-6 grid gap-3 text-left sm:grid-cols-2">
                  {STARTERS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void submit(prompt)}
                      className="rounded-2xl border border-slate-200 px-4 py-3 text-sm text-slate-700 hover:bg-slate-50"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((message) =>
              message.sender_role === 'user' ? (
                <UserMessage key={message.id} message={message} disabled={pending} onEdit={(id, question) => void onEdit(id, question)} />
              ) : (
                <AssistantMessage
                  key={message.id}
                  message={message}
                  disabled={pending}
                  onRegenerate={(id) => void onRegenerate(id)}
                />
              ),
            )}
            {thinking && (
              <div className="flex items-start gap-3">
                <AnalystAvatar />
                <div className="min-w-0 flex-1">
                  <p className="flex h-8 items-center gap-2 text-[13px] font-semibold text-slate-900">
                    {ANALYST_NAME}
                    <span className="text-[11px] font-normal text-slate-400">Analyst</span>
                  </p>
                  {!streamingText && (
                    <p className="flex items-center gap-2 text-[13px] leading-5 text-slate-500">
                      <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-slate-400" />
                      {statusLabel}
                    </p>
                  )}
                  {streamingText ? <MarkdownBody content={streamingText} cursor /> : null}
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="px-4 pt-2 pb-4">
          <ChatComposer
            value={draft}
            disabled={pending}
            placeholder="Message the analyst…"
            onChange={setDraft}
            onSend={() => void submit(draft)}
          />
        </div>
      </section>
    </div>
  )
}
