import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Download,
  Eye,
  FileText,
  Loader2,
  MoreVertical,
  RefreshCw,
  RotateCcw,
  Shield,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type DragEvent } from 'react'
import { toast } from 'sonner'

import {
  deleteDocument,
  formatBytes,
  getDocumentContent,
  getDownloadUrl,
  listDocuments,
  updateDocument,
  uploadDocument,
  type DocAccessLevel,
  type DocStatus,
  type DocumentContent,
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
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [error, setError] = useState<string | null>(null)
  const [q, setQ] = useState('')
  const [debouncedQ, setDebouncedQ] = useState('')
  const [accessFilter, setAccessFilter] = useState<'all' | DocAccessLevel>('all')
  const [statusFilter, setStatusFilter] = useState<'all' | DocStatus>('all')
  const [chunksFilter, setChunksFilter] = useState<'all' | '1' | '2-10' | '10+'>('all')
  const [sizeFilter, setSizeFilter] = useState<'all' | 'small' | 'medium' | 'large'>('all')
  const [sortBy, setSortBy] = useState<
    'default' | 'filename' | 'access_level' | 'doc_status' | 'chunk_count' | 'file_size_bytes'
  >('default')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')
  const [reloadKey, setReloadKey] = useState(0)

  const [uploadAccess, setUploadAccess] = useState<DocAccessLevel>('staff')
  const [uploadModalOpen, setUploadModalOpen] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadingFileName, setUploadingFileName] = useState<string | null>(null)
  const [progress, setProgress] = useState(0)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [selectedIds, setSelectedIds] = useState<Set<string>>(() => new Set())
  const [bulkDeleting, setBulkDeleting] = useState(false)
  const [deleteTargets, setDeleteTargets] = useState<DocumentRecord[] | null>(null)
  const [openMenuId, setOpenMenuId] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [previewDoc, setPreviewDoc] = useState<DocumentContent | null>(null)
  const [previewTitle, setPreviewTitle] = useState<string | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewMode, setPreviewMode] = useState<'pdf' | 'text'>('text')

  useEffect(() => {
    const t = setTimeout(() => setDebouncedQ(q), 250)
    return () => clearTimeout(t)
  }, [q])

  const load = useCallback(() => {
    listDocuments({
      page,
      page_size: pageSize,
      q: debouncedQ,
      access_level: accessFilter === 'all' ? undefined : accessFilter,
      doc_status: statusFilter === 'all' ? undefined : statusFilter,
      chunks: chunksFilter === 'all' ? undefined : chunksFilter,
      size: sizeFilter === 'all' ? undefined : sizeFilter,
      sort_by: sortBy === 'default' ? 'updated_at' : sortBy,
      sort_dir: sortBy === 'default' ? 'desc' : sortDir,
    })
      .then((res) => {
        setDocs(res.items)
        setTotal(res.total)
        setTotalPages(res.total_pages)
        setError(null)
      })
      .catch((err) => setError(getErrorMessage(err, 'Failed to load documents')))
  }, [
    page,
    pageSize,
    debouncedQ,
    accessFilter,
    statusFilter,
    chunksFilter,
    sizeFilter,
    sortBy,
    sortDir,
  ])

  useEffect(() => {
    load()
  }, [load, reloadKey])

  const visibleCount = total
  const currentPage = Math.min(page, totalPages)
  const startIndex = (currentPage - 1) * pageSize
  const paginatedDocs = docs
  const filteredDocs = docs

  const hasActiveFilters =
    q.trim() !== '' ||
    accessFilter !== 'all' ||
    statusFilter !== 'all' ||
    chunksFilter !== 'all' ||
    sizeFilter !== 'all' ||
    sortBy !== 'default'

  function resetFilters() {
    setQ('')
    setDebouncedQ('')
    setAccessFilter('all')
    setStatusFilter('all')
    setChunksFilter('all')
    setSizeFilter('all')
    setSortBy('default')
    setSortDir('asc')
    setPage(1)
  }

  function toggleSort(
    col: 'filename' | 'access_level' | 'doc_status' | 'chunk_count' | 'file_size_bytes',
  ) {
    if (sortBy !== col) {
      setSortBy(col)
      setSortDir('asc')
    } else if (sortDir === 'asc') {
      setSortDir('desc')
    } else {
      setSortBy('default')
      setSortDir('asc')
    }
  }

  useEffect(() => {
    setPage(1)
  }, [debouncedQ, accessFilter, statusFilter, chunksFilter, sizeFilter, sortBy, sortDir, pageSize])

  useEffect(() => {
    setSelectedIds(new Set())
    setOpenMenuId(null)
  }, [page, pageSize, debouncedQ, accessFilter, statusFilter, chunksFilter, sizeFilter, reloadKey])

  useEffect(() => {
    if (!openMenuId) return
    function onDocClick() {
      setOpenMenuId(null)
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setOpenMenuId(null)
    }
    window.addEventListener('click', onDocClick)
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('click', onDocClick)
      window.removeEventListener('keydown', onKey)
    }
  }, [openMenuId])

  useEffect(() => {
    if (!uploadModalOpen) return
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') setUploadModalOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [uploadModalOpen])

  const note = useMemo(
    () =>
      'Adding or replacing a document updates the knowledge base automatically — no code changes required.',
    [],
  )

  async function handleFiles(files: FileList | File[]) {
    const file = Array.from(files)[0]
    if (!file) return
    if (file.size > 10 * 1024 * 1024) {
      toast.error('File too large (maximum size is 10 MB).')
      return
    }
    setUploadModalOpen(false)
    setUploading(true)
    setUploadingFileName(file.name)
    setProgress(0)
    try {
      const result = await uploadDocument(file, uploadAccess, setProgress)
      setReloadKey((k) => k + 1)
      toast.success(
        result.already_up_to_date
          ? `${result.filename} is already up to date (${result.chunk_count} chunks).`
          : result.replaced
            ? `Replaced ${result.filename} (${result.chunk_count} chunks).`
            : `Indexed ${result.filename} (${result.chunk_count} chunks).`,
      )
    } catch (err) {
      toast.error(getErrorMessage(err, 'Upload failed'))
    } finally {
      setUploading(false)
      setUploadingFileName(null)
      setProgress(0)
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    if (e.dataTransfer.files?.length) void handleFiles(e.dataTransfer.files)
  }

  async function onView(doc: DocumentRecord) {
    setPreviewTitle(doc.filename)
    setPreviewDoc(null)
    setPreviewLoading(true)
    try {
      const content = await getDocumentContent(doc.id)
      setPreviewDoc(content)
      setPreviewMode(content.inline_url ? 'pdf' : 'text')
    } catch (err) {
      setPreviewTitle(null)
      toast.error(getErrorMessage(err, 'Could not load document preview'))
    } finally {
      setPreviewLoading(false)
    }
  }

  function closePreview() {
    setPreviewTitle(null)
    setPreviewDoc(null)
    setPreviewLoading(false)
  }

  useEffect(() => {
    if (!previewTitle) return
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') closePreview()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [previewTitle])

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

  function requestDeleteOne(doc: DocumentRecord) {
    setDeleteTargets([doc])
  }

  function requestDeleteSelected() {
    const targets = (paginatedDocs ?? []).filter((d) => selectedIds.has(d.id))
    if (targets.length === 0) return
    setDeleteTargets(targets)
  }

  async function confirmDeleteTargets() {
    if (!deleteTargets || deleteTargets.length === 0) return
    const targets = deleteTargets
    setBulkDeleting(true)
    let deleted = 0
    try {
      for (const doc of targets) {
        await deleteDocument(doc.id)
        deleted += 1
      }
      setDeleteTargets(null)
      setSelectedIds(new Set())
      setReloadKey((k) => k + 1)
      toast.success(
        targets.length === 1
          ? `Deleted ${targets[0].filename}.`
          : `Deleted ${deleted} documents.`,
      )
    } catch (err) {
      if (deleted > 0) setReloadKey((k) => k + 1)
      toast.error(
        getErrorMessage(
          err,
          targets.length === 1
            ? 'Delete failed'
            : `Deleted ${deleted} of ${targets.length}; remaining failed`,
        ),
      )
    } finally {
      setBulkDeleting(false)
    }
  }

  const pageIds = (paginatedDocs ?? []).map((d) => d.id)
  const allPageSelected =
    pageIds.length > 0 && pageIds.every((id) => selectedIds.has(id))

  function toggleSelectAllPage() {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (allPageSelected) {
        for (const id of pageIds) next.delete(id)
      } else {
        for (const id of pageIds) next.add(id)
      }
      return next
    })
  }

  function toggleSelectOne(id: string) {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
          <p className="text-sm text-slate-500">
            Knowledge-base corpus for the trusted analyst ({visibleCount} visible)
          </p>
        </div>
        <button
          type="button"
          disabled={uploading}
          onClick={() => setUploadModalOpen(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {uploading ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          ) : (
            <Upload className="h-4 w-4" aria-hidden />
          )}
          {uploading ? 'Processing…' : 'Upload document'}
        </button>
      </div>

      <div
        role="note"
        className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-900"
      >
        {note}
      </div>

      {uploading && (
        <div
          role="status"
          aria-live="polite"
          className="flex items-center gap-3 rounded-xl border border-sky-200 bg-sky-50/80 px-4 py-3 text-sm text-sky-950"
        >
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-sky-700" aria-hidden />
          <div className="min-w-0 flex-1">
            <div className="flex items-center justify-between gap-2 text-xs font-medium">
              <span className="truncate">
                {progress < 100
                  ? `Uploading ${uploadingFileName ?? 'document'}…`
                  : `Parsing & indexing ${uploadingFileName ?? 'document'}…`}
              </span>
              <span className="shrink-0 tabular-nums text-sky-700">
                {progress < 100 ? `${progress}%` : 'Indexing'}
              </span>
            </div>
            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-sky-200/80">
              <div
                className={`h-full rounded-full bg-sky-600 transition-all duration-200 ${
                  progress >= 100 ? 'w-full animate-pulse' : ''
                }`}
                style={progress < 100 ? { width: `${Math.max(progress, 6)}%` } : undefined}
              />
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2.5">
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
        <select
          value={chunksFilter}
          onChange={(e) =>
            setChunksFilter(e.target.value as 'all' | '1' | '2-10' | '10+')
          }
          aria-label="Filter by chunks"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="all">All chunks</option>
          <option value="1">1 chunk</option>
          <option value="2-10">2–10 chunks</option>
          <option value="10+">10+ chunks</option>
        </select>
        <select
          value={sizeFilter}
          onChange={(e) =>
            setSizeFilter(e.target.value as 'all' | 'small' | 'medium' | 'large')
          }
          aria-label="Filter by size"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="all">All sizes</option>
          <option value="small">&lt; 10 KB</option>
          <option value="medium">10 KB – 1 MB</option>
          <option value="large">&gt; 1 MB</option>
        </select>
        <button
          type="button"
          onClick={resetFilters}
          disabled={!hasActiveFilters}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-45"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden />
          Reset
        </button>
      </div>

      {selectedIds.size > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-100/80 px-4 py-2.5 text-sm">
          <span className="font-medium text-slate-800">
            {selectedIds.size} document{selectedIds.size === 1 ? '' : 's'} selected
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setSelectedIds(new Set())}
              disabled={bulkDeleting}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Clear selection
            </button>
            <button
              type="button"
              onClick={requestDeleteSelected}
              disabled={bulkDeleting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden />
              Delete selected ({selectedIds.size})
            </button>
          </div>
        </div>
      )}

      {error ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      ) : filteredDocs === null ? (
        <div className="flex items-center gap-2 text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Loading documents…
        </div>
      ) : filteredDocs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No documents match these filters.
        </div>
      ) : (
        <div className="overflow-visible rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="w-10 px-4 py-3">
                  <input
                    type="checkbox"
                    checked={allPageSelected}
                    onChange={toggleSelectAllPage}
                    aria-label="Select all documents on this page"
                    className="h-4 w-4 rounded border-slate-300 text-slate-900 accent-slate-900"
                  />
                </th>
                {(
                  [
                    ['filename', 'Filename'],
                    ['access_level', 'Access'],
                    ['doc_status', 'Status'],
                    ['chunk_count', 'Chunks'],
                    ['file_size_bytes', 'Size'],
                  ] as const
                ).map(([col, label]) => {
                  const active = sortBy === col
                  return (
                    <th key={col} className="px-4 py-3 font-medium">
                      <button
                        type="button"
                        onClick={() => toggleSort(col)}
                        className="inline-flex items-center gap-1 uppercase tracking-wide hover:text-slate-800"
                      >
                        {label}
                        {active ? (
                          sortDir === 'asc' ? (
                            <ArrowUp className="h-3 w-3 text-slate-800" aria-hidden />
                          ) : (
                            <ArrowDown className="h-3 w-3 text-slate-800" aria-hidden />
                          )
                        ) : (
                          <ArrowUpDown className="h-3 w-3 opacity-40" aria-hidden />
                        )}
                      </button>
                    </th>
                  )
                })}
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(paginatedDocs ?? []).map((doc) => {
                const busy = busyId === doc.id || bulkDeleting
                const checked = selectedIds.has(doc.id)
                const menuOpen = openMenuId === doc.id
                return (
                  <tr key={doc.id} className={checked ? 'bg-sky-50/50' : undefined}>
                    <td className="w-10 px-4 py-3">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleSelectOne(doc.id)}
                        aria-label={`Select ${doc.filename}`}
                        className="h-4 w-4 rounded border-slate-300 text-slate-900 accent-slate-900"
                      />
                    </td>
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
                    <td className="relative px-4 py-3 text-right">
                      <button
                        type="button"
                        disabled={busy}
                        aria-label={`Actions for ${doc.filename}`}
                        aria-expanded={menuOpen}
                        onClick={(e) => {
                          e.stopPropagation()
                          setOpenMenuId(menuOpen ? null : doc.id)
                        }}
                        className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900 disabled:opacity-50"
                      >
                        <MoreVertical className="h-4 w-4" aria-hidden />
                      </button>

                      {menuOpen && (
                        <div
                          role="menu"
                          onClick={(e) => e.stopPropagation()}
                          className="absolute right-4 top-11 z-30 w-44 rounded-xl border border-slate-200 bg-white py-1.5 text-left shadow-lg"
                        >
                          <button
                            type="button"
                            role="menuitem"
                            onClick={() => {
                              setOpenMenuId(null)
                              void onView(doc)
                            }}
                            className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <Eye className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                            View
                          </button>
                          <button
                            type="button"
                            role="menuitem"
                            onClick={() => {
                              setOpenMenuId(null)
                              void onDownload(doc)
                            }}
                            className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <Download className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                            Download
                          </button>
                          {canUseLeadership && (
                            <>
                              <div className="my-1 border-t border-slate-100" />
                              <button
                                type="button"
                                role="menuitem"
                                onClick={() => {
                                  setOpenMenuId(null)
                                  void onToggleAccess(doc)
                                }}
                                className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                <Shield className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                                Toggle access
                              </button>
                              <button
                                type="button"
                                role="menuitem"
                                disabled={doc.doc_status === 'superseded'}
                                onClick={() => {
                                  setOpenMenuId(null)
                                  void onToggleStatus(doc)
                                }}
                                className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-45"
                              >
                                <RefreshCw className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                                Toggle status
                              </button>
                            </>
                          )}
                          <div className="my-1 border-t border-slate-100" />
                          <button
                            type="button"
                            role="menuitem"
                            onClick={() => {
                              setOpenMenuId(null)
                              requestDeleteOne(doc)
                            }}
                            className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden />
                            Delete
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50/60 px-4 py-3 text-xs text-slate-600">
            <div className="flex flex-wrap items-center gap-3">
              <span>
                Showing{' '}
                <strong className="font-medium text-slate-900">
                  {startIndex + 1}–{Math.min(startIndex + pageSize, visibleCount)}
                </strong>{' '}
                of <strong className="font-medium text-slate-900">{visibleCount}</strong>
              </span>
              <label className="inline-flex items-center gap-1.5">
                <span>Rows per page</span>
                <select
                  value={pageSize}
                  onChange={(e) => setPageSize(Number(e.target.value))}
                  aria-label="Rows per page"
                  className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800"
                >
                  <option value={10}>10</option>
                  <option value={20}>20</option>
                  <option value={50}>50</option>
                </select>
              </label>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={currentPage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Previous
              </button>
              <span className="tabular-nums text-slate-700">
                Page {currentPage} of {totalPages}
              </span>
              <button
                type="button"
                disabled={currentPage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {deleteTargets && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[1px]"
          onClick={() => {
            if (!bulkDeleting) setDeleteTargets(null)
          }}
          role="dialog"
          aria-modal="true"
          aria-label="Confirm delete"
        >
          <div
            className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-100 text-rose-600">
                  <Trash2 className="h-5 w-5" aria-hidden />
                </div>
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    {deleteTargets.length === 1
                      ? 'Delete document?'
                      : `Delete ${deleteTargets.length} documents?`}
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-500">
                    This permanently removes the file from storage and all indexed chunks.
                  </p>
                </div>
              </div>
              <button
                type="button"
                disabled={bulkDeleting}
                onClick={() => setDeleteTargets(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50"
                aria-label="Close delete confirmation"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 max-h-40 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
              {deleteTargets.length === 1 ? (
                <span className="font-medium text-slate-900">
                  {deleteTargets[0].filename}
                </span>
              ) : (
                <ul className="list-disc space-y-1 pl-4">
                  {deleteTargets.map((doc) => (
                    <li key={doc.id} className="truncate font-medium text-slate-900">
                      {doc.filename}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                disabled={bulkDeleting}
                onClick={() => setDeleteTargets(null)}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={bulkDeleting}
                onClick={() => void confirmDeleteTargets()}
                className="inline-flex items-center gap-2 rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-700 disabled:opacity-60"
              >
                {bulkDeleting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
                {bulkDeleting
                  ? 'Deleting…'
                  : deleteTargets.length === 1
                    ? 'Delete file'
                    : `Delete ${deleteTargets.length} files`}
              </button>
            </div>
          </div>
        </div>
      )}

      {uploadModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[1px]"
          onClick={() => setUploadModalOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-label="Upload document"
        >
          <div
            className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Upload document</h2>
                <p className="mt-0.5 text-sm text-slate-500">
                  PDF, DOCX, TXT, or Markdown (up to 10 MB). Restricted / DRAFT cues are
                  detected automatically.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setUploadModalOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Close upload modal"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {canUseLeadership && (
              <div className="mt-4">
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
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="staff">Staff</option>
                  <option value="leadership">Leadership</option>
                </select>
              </div>
            )}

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
              <label className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800">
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
          </div>
        </div>
      )}

      {previewTitle && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[1px]"
          onClick={closePreview}
          role="dialog"
          aria-modal="true"
          aria-label={`Preview ${previewTitle}`}
        >
          <div
            className="flex max-h-[85vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-3.5">
              <div className="min-w-0">
                <h3 className="truncate text-base font-semibold text-slate-900">
                  {previewTitle}
                </h3>
                {previewDoc && (
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                    <RoleBadge role={previewDoc.access_level} />
                    <StatusPill status={previewDoc.doc_status} />
                    <span>{previewDoc.chunk_count} chunk{previewDoc.chunk_count === 1 ? '' : 's'}</span>
                    <span>•</span>
                    <span>{formatBytes(previewDoc.file_size_bytes)}</span>
                  </div>
                )}
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {previewDoc?.inline_url && (
                  <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                    <button
                      type="button"
                      onClick={() => setPreviewMode('pdf')}
                      className={`rounded-md px-2.5 py-1 font-medium transition ${
                        previewMode === 'pdf'
                          ? 'bg-white text-slate-900 shadow-xs'
                          : 'text-slate-500 hover:text-slate-800'
                      }`}
                    >
                      PDF
                    </button>
                    <button
                      type="button"
                      onClick={() => setPreviewMode('text')}
                      className={`rounded-md px-2.5 py-1 font-medium transition ${
                        previewMode === 'text'
                          ? 'bg-white text-slate-900 shadow-xs'
                          : 'text-slate-500 hover:text-slate-800'
                      }`}
                    >
                      Extracted text
                    </button>
                  </div>
                )}
                <button
                  type="button"
                  onClick={closePreview}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                  aria-label="Close preview"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="min-h-[16rem] flex-1 overflow-y-auto p-5">
              {previewLoading ? (
                <div className="flex h-48 items-center justify-center gap-2 text-sm text-slate-500">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Loading preview…
                </div>
              ) : previewDoc?.inline_url && previewMode === 'pdf' ? (
                <iframe
                  src={previewDoc.inline_url}
                  title={previewDoc.filename}
                  className="h-[68vh] w-full rounded-lg border border-slate-200"
                />
              ) : previewDoc && previewDoc.chunks.length > 0 ? (
                <div className="space-y-4">
                  {previewDoc.chunks.map((chunk) => (
                    <div
                      key={chunk.chunk_index}
                      className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
                    >
                      <div className="mb-2 flex items-center justify-between text-[11px] font-medium uppercase tracking-wide text-slate-400">
                        <span>{chunk.section_label || `Chunk ${chunk.chunk_index + 1}`}</span>
                        {chunk.is_table && (
                          <span className="rounded bg-slate-200/80 px-1.5 py-0.5 text-slate-600">
                            Table
                          </span>
                        )}
                      </div>
                      <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-relaxed text-slate-800">
                        {chunk.content}
                      </pre>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-slate-500">No preview content available.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
