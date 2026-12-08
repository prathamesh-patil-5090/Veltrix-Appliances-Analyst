import { MessageSquare } from 'lucide-react'

import { RoleBadge } from '../components/common/RoleBadge'
import { useRole } from '../context/RoleContext'

/** Placeholder until the chat UI is built. */
export default function ChatPage() {
  const { activeRole } = useRole()

  return (
    <div className="mx-auto max-w-lg rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
      <MessageSquare className="mx-auto h-8 w-8 text-slate-400" aria-hidden />
      <h1 className="mt-3 text-lg font-semibold">Analyst Chat</h1>
      <p className="mt-1 text-sm text-slate-500">Coming next.</p>
      <div className="mt-3 flex justify-center">
        <RoleBadge role={activeRole} />
      </div>
    </div>
  )
}
