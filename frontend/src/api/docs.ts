import apiClient, { type AppRole } from './client'

export type DocAccessLevel = AppRole
export type DocStatus = 'final' | 'draft' | 'superseded'

export type DocumentRecord = {
  id: string
  filename: string
  s3_key: string
  content_type: string
  file_size_bytes: number
  access_level: DocAccessLevel
  doc_status: DocStatus
  content_sha256: string
  chunk_count: number
  created_at: string
  updated_at: string
  replaced?: boolean
  already_up_to_date?: boolean
}

export type DownloadUrl = {
  url: string
  expires_in: number
  filename: string
}

export type DocumentChunkPreview = {
  chunk_index: number
  section_label: string | null
  is_table: boolean
  content: string
}

export type DocumentContent = {
  id: string
  filename: string
  content_type: string
  file_size_bytes: number
  access_level: DocAccessLevel
  doc_status: DocStatus
  chunk_count: number
  inline_url: string | null
  chunks: DocumentChunkPreview[]
}

export type DocumentListResponse = {
  items: DocumentRecord[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export async function listDocuments(params?: {
  page?: number
  page_size?: number
  q?: string
  access_level?: DocAccessLevel
  doc_status?: DocStatus
  chunks?: '1' | '2-10' | '10+'
  size?: 'small' | 'medium' | 'large'
  sort_by?:
    | 'updated_at'
    | 'filename'
    | 'access_level'
    | 'doc_status'
    | 'chunk_count'
    | 'file_size_bytes'
  sort_dir?: 'asc' | 'desc'
}): Promise<DocumentListResponse> {
  const { data } = await apiClient.get<DocumentListResponse>('/api/v1/docs', {
    params: {
      page: params?.page ?? 1,
      page_size: params?.page_size ?? 10,
      q: params?.q?.trim() || undefined,
      access_level: params?.access_level,
      doc_status: params?.doc_status,
      chunks: params?.chunks,
      size: params?.size,
      sort_by: params?.sort_by,
      sort_dir: params?.sort_dir,
    },
  })
  return data
}

export async function uploadDocument(
  file: File,
  accessLevel: DocAccessLevel,
  onProgress?: (pct: number) => void,
): Promise<DocumentRecord> {
  const form = new FormData()
  form.append('file', file)
  form.append('access_level', accessLevel)
  const { data } = await apiClient.post<DocumentRecord>('/api/v1/docs/upload', form, {
    // Let the browser set multipart boundary — do not force Content-Type.
    onUploadProgress: (evt) => {
      if (!onProgress || !evt.total) return
      onProgress(Math.round((evt.loaded / evt.total) * 100))
    },
  })
  return data
}

export async function updateDocument(
  docId: string,
  patch: { access_level?: DocAccessLevel; doc_status?: Exclude<DocStatus, 'superseded'> },
): Promise<DocumentRecord> {
  const { data } = await apiClient.patch<DocumentRecord>(`/api/v1/docs/${docId}`, patch)
  return data
}

export async function getDownloadUrl(docId: string): Promise<DownloadUrl> {
  const { data } = await apiClient.get<DownloadUrl>(`/api/v1/docs/${docId}/download`)
  return data
}

export async function getDocumentContent(docId: string): Promise<DocumentContent> {
  const { data } = await apiClient.get<DocumentContent>(`/api/v1/docs/${docId}/content`)
  return data
}

export async function deleteDocument(docId: string): Promise<void> {
  await apiClient.delete(`/api/v1/docs/${docId}`)
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / (1024 * 1024)).toFixed(1)} MB`
}
