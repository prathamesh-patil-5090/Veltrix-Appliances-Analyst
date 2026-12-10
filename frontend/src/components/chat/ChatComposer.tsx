import { ArrowUp } from 'lucide-react'
import { useRef, type KeyboardEvent } from 'react'

export function ChatComposer({
  value,
  disabled,
  placeholder,
  onChange,
  onSend,
}: {
  value: string
  disabled: boolean
  placeholder: string
  onChange: (value: string) => void
  onSend: () => void
}) {
  const box = useRef<HTMLTextAreaElement>(null)
  const canSend = value.trim().length > 0 && !disabled

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      if (canSend) onSend()
    }
  }

  return (
    <div className="mx-auto w-full max-w-3xl">
      <div className="flex items-end gap-1 rounded-[26px] border border-slate-200 bg-slate-100 p-2 shadow-sm focus-within:shadow-md">
        <textarea
          ref={box}
          rows={1}
          value={value}
          disabled={disabled}
          placeholder={placeholder}
          onChange={(event) => {
            onChange(event.target.value)
            const node = event.target
            node.style.height = 'auto'
            node.style.height = `${Math.min(node.scrollHeight, 160)}px`
          }}
          onKeyDown={onKeyDown}
          className="max-h-40 min-h-9 flex-1 resize-none bg-transparent px-2 py-2 text-[15px] text-slate-900 outline-none placeholder:text-slate-400 disabled:opacity-60"
        />
        <button
          type="button"
          onClick={onSend}
          disabled={!canSend}
          aria-label="Send"
          className="mb-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-900 text-white transition active:scale-95 disabled:bg-slate-300 disabled:text-slate-500"
        >
          <ArrowUp className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}
