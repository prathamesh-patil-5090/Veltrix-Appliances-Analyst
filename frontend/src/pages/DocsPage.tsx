import {
  Download,
  FileText,
  Loader2,
  Trash2,
  Upload,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type DragEvent } from 'react'
import { toast } from 'sonner'

import {
  deleteDocument,
  formatBytes,
  getDownloadUrl,
  listDocuments,
  updateDocument,
  uploadDocument,
  type DocAccessLevel,
  type DocStatus,
  type DocumentRecord,
} from '../api/docs'
import { getErrorMessage } from '../api/errors'
import { RoleBadge } from '../components/common/RoleBadge'
import { useRole } from '../context/RoleContext'

function StatusPill({ status }: { status: DocStatus }) {
  const styles: Record<DocStatus, string> = {
    final: 'bg-emerald-100 text-emerald-800',
    draft: 'bg-amber-100 text-amber-800',
    superseded: 'bg-slate-100 text-slate-500',
  }
  return (
    <span
      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${styles[status]}`}
    >
      {status}
    </span>
  )
}

export default function DocsPage() {
  const { canUseLeadership } = useRole()
  const [docs, setDocs] = useState<DocumentRecord[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [q, setQ] = useState('')
  const [debouncedQ, setDebouncedQ] = useState('')
  const [accessFilter, setAccessFilter] = useState<'all' | DocAccessLevel>('all')
  const [statusFilter, setStatusFilter] = useState<'all' | DocStatus>('all')
  const [reloadKey, setReloadKey] = useState(0)

  const [uploadAccess, setUploadAccess] = useState<DocAccessLevel>('staff')
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [indexing, setIndexing] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)

  useEffect(() => {
    const t = setTimeout(() => setDebouncedQ(q), 250)
    return () => clearTimeout(t)
  }, [q])

  const load = useCallback(() => {
    listDocuments({
      q: debouncedQ,
      access_level: accessFilter === 'all' ? undefined : accessFilter,
      doc_status: statusFilter === 'all' ? undefined : statusFilter,
    })
      .then((rows) => {
        setDocs(rows)
        setError(null)
      })
      .catch((err) => setError(getErrorMessage(err, 'Failed to load documents')))
  }, [debouncedQ, accessFilter, statusFilter])

  useEffect(() => {
    load()
  }, [load, reloadKey])

  const visibleCount = docs?.length ?? 0

  const note = useMemo(
    () =>
      'Adding or replacing a document updates the knowledge base automatically — no code changes required.',
    [],
  )

  async function handleFiles(files: FileList | File[]) {
    const file = Array.from(files)[0]
    if (!file) return
    setUploading(true)
    setIndexing(false)
    setProgress(0)
    try {
      const result = await uploadDocument(file, uploadAccess, setProgress)
      setIndexing(true)
      setReloadKey((k) => k + 1)
      toast.success(
        result.replaced
          ? `Replaced ${result.filename} (${result.chunk_count} chunks).`
          : `Indexed ${result.filename} (${result.chunk_count} chunks).`,
      )
    } catch (err) {
      toast.error(getErrorMessage(err, 'Upload failed'))
    } finally {
      setUploading(false)
      setIndexing(false)
      setProgress(0)
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    if (e.dataTransfer.files?.length) void handleFiles(e.dataTransfer.files)
  }

  async function onDownload(doc: DocumentRecord) {
    setBusyId(doc.id)
    try {
      const { url } = await getDownloadUrl(doc.id)
      window.open(url, '_blank', 'noopener,noreferrer')
    } catch (err) {
      toast.error(getErrorMessage(err, 'Download failed'))
    } finally {
      setBusyId(null)
    }
  }

  async function onToggleAccess(doc: DocumentRecord) {
    const next: DocAccessLevel =
      doc.access_level === 'staff' ? 'leadership' : 'staff'
    setBusyId(doc.id)
    try {
      const updated = await updateDocument(doc.id, { access_level: next })
      setDocs((prev) => prev?.map((d) => (d.id === updated.id ? updated : d)) ?? prev)
      toast.success(`${updated.filename} is now ${updated.access_level}.`)
    } catch (err) {
      toast.error(getErrorMessage(err, 'Could not update access'))
    } finally {
      setBusyId(null)
    }
  }

  async function onToggleStatus(doc: DocumentRecord) {
    if (doc.doc_status === 'superseded') return
    const next = doc.doc_status === 'final' ? 'draft' : 'final'
    setBusyId(doc.id)
    try {
      const updated = await updateDocument(doc.id, { doc_status: next })
      setDocs((prev) => prev?.map((d) => (d.id === updated.id ? updated : d)) ?? prev)
      toast.success(`${updated.filename} marked ${updated.doc_status}.`)
    } catch (err) {
      toast.error(getErrorMessage(err, 'Could not update status'))
    } finally {
      setBusyId(null)
    }
  }

  async function onDelete(doc: DocumentRecord) {
    if (!window.confirm(`Delete ${doc.filename}? This removes S3 object and chunks.`)) {
      return
    }
    setBusyId(doc.id)
    try {
      await deleteDocument(doc.id)
      setDocs((prev) => prev?.filter((d) => d.id !== doc.id) ?? prev)
      toast.success(`Deleted ${doc.filename}.`)
    } catch (err) {
      toast.error(getErrorMessage(err, 'Delete failed'))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
        <p className="text-sm text-slate-500">
          Knowledge-base corpus for the trusted analyst ({visibleCount} visible)
        </p>
      </div>

      <div
        role="note"
        className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-900"
      >
        {note}
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="font-semibold">Upload</h2>
        <p className="text-sm text-slate-500">
          PDF, DOCX, TXT, or Markdown. Restricted / DRAFT cues in the file are detected
          automatically.
        </p>

        <div className="mt-4 flex flex-wrap items-end gap-3">
          {canUseLeadership && (
            <div>
              <label
                htmlFor="upload-access"
                className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500"
              >
                Access level
              </label>
              <select
                id="upload-access"
                value={uploadAccess}
                onChange={(e) => setUploadAccess(e.target.value as DocAccessLevel)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="staff">Staff</option>
                <option value="leadership">Leadership</option>
              </select>
            </div>
          )}
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800">
            <Upload className="h-4 w-4" aria-hidden />
            Choose file
            <input
              type="file"
              className="hidden"
              accept=".pdf,.docx,.txt,.md,.markdown"
              disabled={uploading}
              onChange={(e) => {
                if (e.target.files) void handleFiles(e.target.files)
                e.target.value = ''
              }}
            />
          </label>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`mt-4 flex flex-col items-center justify-center rounded-xl border border-dashed px-6 py-10 text-center transition ${
            dragging
              ? 'border-slate-800 bg-slate-50'
              : 'border-slate-300 bg-slate-50/60'
          }`}
        >
          <FileText className="h-8 w-8 text-slate-400" aria-hidden />
          <p className="mt-2 text-sm font-medium text-slate-700">
            Drop a document here to index it
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Same filename replaces the previous object and chunks.
          </p>
          {(uploading || indexing) && (
            <p className="mt-3 flex items-center gap-2 text-sm text-slate-600">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              {uploading
                ? `Uploading… ${progress}%`
                : 'Parsing, embedding, and indexing…'}
            </p>
          )}
        </div>
      </section>

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search by filename"
          aria-label="Search documents"
          className="min-w-[14rem] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-slate-500"
        />
        <select
          value={accessFilter}
          onChange={(e) => setAccessFilter(e.target.value as 'all' | DocAccessLevel)}
          aria-label="Filter by access"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="all">All access</option>
          <option value="staff">Staff</option>
          {canUseLeadership && <option value="leadership">Leadership</option>}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as 'all' | DocStatus)}
          aria-label="Filter by status"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="all">All statuses</option>
          <option value="final">Final</option>
          <option value="draft">Draft</option>
          <option value="superseded">Superseded</option>
        </select>
      </div>

      {error ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      ) : docs === null ? (
        <div className="flex items-center gap-2 text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Loading documents…
        </div>
      ) : docs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No documents match these filters.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">Filename</th>
                <th className="px-4 py-3 font-medium">Access</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Chunks</th>
                <th className="px-4 py-3 font-medium">Size</th>
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {docs.map((doc) => {
                const busy = busyId === doc.id
                return (
                  <tr key={doc.id}>
                    <td className="px-4 py-3 font-medium">{doc.filename}</td>
                    <td className="px-4 py-3">
                      <RoleBadge role={doc.access_level} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusPill status={doc.doc_status} />
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-600">
                      {doc.chunk_count}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-600">
                      {formatBytes(doc.file_size_bytes)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap justify-end gap-2">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void onDownload(doc)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50 disabled:opacity-50"
                        >
                          <Download className="h-3.5 w-3.5" aria-hidden /> Download
                        </button>
                        {canUseLeadership && (
                          <>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => void onToggleAccess(doc)}
                              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50 disabled:opacity-50"
                            >
                              Toggle access
                            </button>
                            <button
                              type="button"
                              disabled={busy || doc.doc_status === 'superseded'}
                              onClick={() => void onToggleStatus(doc)}
                              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50 disabled:opacity-50"
                            >
                              Toggle status
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => void onDelete(doc)}
                              className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
                            >
                              <Trash2 className="h-3.5 w-3.5" aria-hidden /> Delete
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
