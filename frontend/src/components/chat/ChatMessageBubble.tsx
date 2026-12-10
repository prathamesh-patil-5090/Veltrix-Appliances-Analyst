import { Check, Copy, Pencil, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

import type { Components } from 'react-markdown'

import type { ChatMessage } from '../../api/chat'
import { ANALYST_NAME, AnalystAvatar } from './AnalystIdentity'
import { CitationBadge } from './CitationBadge'
import { InlineChart } from './InlineChart'

const ABSTAIN_TEXT = 'This information is not available in the accessible documents.'

export function presentAnswer(content: string): { text: string; abstained: boolean } {
  const trimmed = content.trim().replace(/^```(?:json)?\s*|\s*```$/gi, '')
  if (trimmed.startsWith('{') && trimmed.includes('"abstained"')) {
    try {
      const data = JSON.parse(trimmed) as { answer?: string; abstained?: boolean }
      if ('abstained' in data || 'answer' in data) {
        const answer = String(data.answer ?? '').trim()
        if (data.abstained || !answer) return { text: ABSTAIN_TEXT, abstained: true }
        return { text: answer, abstained: false }
      }
    } catch {
      // Leave non-JSON prose unchanged.
    }
  }
  return { text: content, abstained: false }
}

export function formatLatency(ms: number): string {
  const seconds = ms >= 50 ? ms / 1000 : ms
  return `${seconds.toFixed(1)}s`
}

const markdownComponents: Components = {
  table: ({ children }) => (
    <div className="my-3 overflow-x-auto">
      <table className="w-full border-collapse text-[13px] leading-5">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border border-slate-200 bg-slate-50 px-3 py-1.5 text-left font-semibold text-slate-700">
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td className="border border-slate-200 px-3 py-1.5 align-top text-slate-800">{children}</td>
  ),
}

export function MarkdownBody({ content, cursor = false }: { content: string; cursor?: boolean }) {
  return (
    <div className="max-w-none text-[15px] leading-7 text-slate-800 [&_code]:rounded [&_code]:bg-slate-100 [&_code]:px-1 [&_ol]:my-2 [&_ol]:list-decimal [&_ol]:pl-5 [&_p]:my-2 [&_pre]:my-3 [&_pre]:overflow-x-auto [&_pre]:rounded-xl [&_pre]:bg-slate-100 [&_pre]:p-3 [&_ul]:my-2 [&_ul]:list-disc [&_ul]:pl-5">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
        {content}
      </ReactMarkdown>
      {cursor && <span className="inline-block h-4 w-1.5 animate-pulse rounded-sm bg-slate-400 align-middle" />}
    </div>
  )
}

export function UserMessage({
  message,
  disabled,
  onEdit,
}: {
  message: ChatMessage
  disabled: boolean
  onEdit: (messageId: string, question: string) => void
}) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(message.content)

  if (editing) {
    return (
      <div className="flex justify-end">
        <div className="w-full max-w-2xl rounded-3xl bg-slate-100 p-4">
          <textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            className="min-h-20 w-full resize-none bg-transparent text-[15px] text-slate-900 outline-none"
            autoFocus
          />
          <div className="mt-3 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setDraft(message.content)
                setEditing(false)
              }}
              className="rounded-full px-3 py-1.5 text-[12px] font-medium text-slate-500 hover:bg-slate-200"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={disabled || !draft.trim()}
              onClick={() => {
                setEditing(false)
                if (draft.trim() && draft.trim() !== message.content) onEdit(message.id, draft.trim())
              }}
              className="rounded-full bg-slate-900 px-4 py-1.5 text-[12px] font-medium text-white disabled:opacity-40"
            >
              Send
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="group flex justify-end">
      <div className="flex max-w-[min(100%,42rem)] items-center gap-2">
        <button
          type="button"
          title="Edit"
          disabled={disabled}
          onClick={() => {
            setDraft(message.content)
            setEditing(true)
          }}
          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-slate-400 opacity-0 transition-opacity group-hover:opacity-100 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-40"
        >
          <Pencil className="h-3.5 w-3.5" />
        </button>
        <div className="rounded-3xl bg-slate-100 px-5 py-3 text-[15px] leading-relaxed text-slate-900">
          {message.content}
        </div>
      </div>
    </div>
  )
}

export function AssistantMessage({
  message,
  disabled,
  onRegenerate,
}: {
  message: ChatMessage
  disabled: boolean
  onRegenerate: (messageId: string) => void
}) {
  const [copied, setCopied] = useState(false)
  const shown = presentAnswer(message.content)
  const abstained = message.abstained || shown.abstained

  async function copy() {
    await navigator.clipboard.writeText(message.content)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1200)
  }

  return (
    <div className="group flex items-start gap-3">
      <AnalystAvatar />
      <div className="min-w-0 flex-1">
        <div className="mb-1 flex h-8 flex-wrap items-center gap-2">
          <span className="text-[13px] font-semibold text-slate-900">{ANALYST_NAME}</span>
          <span className="text-[11px] text-slate-400">Analyst</span>
          {abstained && (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-800">
              Insufficient data
            </span>
          )}
          {message.latency_ms != null && (
            <span className="text-[11px] tabular-nums text-slate-400" title="Response time">
              {formatLatency(message.latency_ms)}
            </span>
          )}
        </div>
        <MarkdownBody content={shown.text} />
        {message.chart && <InlineChart chart={message.chart} />}
        {message.citations.length > 0 && (
          <div className="mt-3 space-y-2">
            <p className="text-[12px] font-medium text-slate-400">Sources</p>
            {message.citations.map((citation) => (
              <CitationBadge key={citation.chunk_id} citation={citation} />
            ))}
          </div>
        )}
        <div className="mt-2 flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
          <button
            type="button"
            onClick={() => void copy()}
            className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-[12px] text-slate-500 hover:bg-slate-100 hover:text-slate-800"
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button
            type="button"
            disabled={disabled}
            onClick={() => onRegenerate(message.id)}
            className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-[12px] text-slate-500 hover:bg-slate-100 hover:text-slate-800 disabled:opacity-40"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Regenerate
          </button>
        </div>
      </div>
    </div>
  )
}
