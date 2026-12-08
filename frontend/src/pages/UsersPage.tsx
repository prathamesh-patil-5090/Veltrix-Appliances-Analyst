import { ChevronLeft, ChevronRight, Loader2, UserPlus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'

import { getErrorMessage, getErrorStatus } from '../api/errors'
import { listUsers, type UserPage, type UserRecord } from '../api/users'
import { AccessRestricted } from '../components/common/AccessRestricted'
import { CreateUserModal } from '../components/users/CreateUserModal'
import { DeleteUserModal } from '../components/users/DeleteUserModal'
import { EditUserModal } from '../components/users/EditUserModal'
import { UsersTable } from '../components/users/UsersTable'
import { useAuth } from '../context/AuthContext'

const PAGE_SIZE = 10

export default function UsersPage() {
  const { user: me } = useAuth()
  const [page, setPage] = useState(1)
  const [data, setData] = useState<UserPage | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [forbidden, setForbidden] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)
  const [showCreate, setShowCreate] = useState(false)
  const [editing, setEditing] = useState<UserRecord | null>(null)
  const [deleting, setDeleting] = useState<UserRecord | null>(null)

  useEffect(() => {
    let cancelled = false
    listUsers({ page, pageSize: PAGE_SIZE })
      .then((result) => {
        if (cancelled) return
        setData(result)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        if (getErrorStatus(err) === 403) setForbidden(true)
        else setError(getErrorMessage(err, 'Failed to load users'))
      })
    return () => {
      cancelled = true
    }
  }, [page, reloadKey])

  useEffect(() => {
    if (data && data.items.length === 0 && page > 1) {
      setPage((current) => current - 1)
    }
  }, [data, page])

  if (!me) return null
  if (forbidden) return <AccessRestricted />

  const total = data?.total ?? 0
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const from = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1
  const to = Math.min(page * PAGE_SIZE, total)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Users</h1>
          <p className="text-sm text-slate-500">
            {data ? `${total} account${total === 1 ? '' : 's'}` : 'Accounts'}
          </p>
        </div>
        {me.is_superuser && (
          <button
            type="button"
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            <UserPlus className="h-4 w-4" aria-hidden /> Create user
          </button>
        )}
      </div>

      {error ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      ) : data === null ? (
        <div className="flex items-center gap-2 text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Loading users…
        </div>
      ) : (
        <>
          <UsersTable
            users={data.items}
            currentUserId={me.id}
            canManage={me.is_superuser}
            onEdit={setEditing}
            onDelete={setDeleting}
          />

          <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
            <p>
              Showing {from}–{to} of {total}
            </p>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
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
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Next <ChevronRight className="h-4 w-4" aria-hidden />
              </button>
            </div>
          </div>
        </>
      )}

      {showCreate && (
        <CreateUserModal
          onClose={() => setShowCreate(false)}
          onCreated={(created) => {
            setShowCreate(false)
            setPage(1)
            setReloadKey((k) => k + 1)
            toast.success(`Created ${created.full_name}.`)
          }}
        />
      )}

      {editing && (
        <EditUserModal
          user={editing}
          isSelf={editing.id === me.id}
          onClose={() => setEditing(null)}
          onSaved={(updated) => {
            setEditing(null)
            setData((prev) =>
              prev
                ? {
                    ...prev,
                    items: prev.items.map((u) => (u.id === updated.id ? updated : u)),
                  }
                : prev,
            )
            toast.success(`Updated ${updated.full_name}.`)
          }}
        />
      )}

      {deleting && (
        <DeleteUserModal
          user={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={() => {
            const name = deleting.full_name
            setDeleting(null)
            setReloadKey((k) => k + 1)
            toast.success(`Deleted ${name}.`)
          }}
        />
      )}
    </div>
  )
}
