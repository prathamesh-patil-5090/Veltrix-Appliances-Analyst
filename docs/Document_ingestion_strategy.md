# Document ingestion strategy

How Veltrix stores, indexes, and protects uploaded documents. This is the knowledge base chat retrieval searches.

## What happens on upload

1. The file is read in chunks and rejected at 10 MB (`413`).
2. Only `.pdf`, `.docx`, `.txt`, and `.md` are accepted. The bytes must match the extension (`400` otherwise).
3. If the same filename was uploaded before with the same SHA-256 hash, ingestion stops and the API returns `already_up_to_date`. Nothing is re-parsed or re-embedded.
4. The file is parsed on a worker thread with a 20 second timeout. PDFs over **15 pages** are rejected.
5. Extracted text under 40 characters is rejected (`422`). Nothing is written to storage or Postgres. This catches empty files and image-only scans.
6. The filename and the parsed text are scanned for `RESTRICTED: Leadership only` and for `DRAFT` / `v0.`. Those markers set `access_level` and `doc_status`. A staff user cannot force leadership access; the marker can still raise it.
7. Text is chunked, embedded, and saved. More than 200 chunks is rejected (`422`).
8. The original bytes go to the S3 bucket (`S3_BUCKET_NAME`, default `veltrix-dev`). Metadata and chunks go to Postgres in one transaction.
9. After a successful index, and after a document is deleted, the dashboard is rebuilt from the indexed chunks (`refresh_dashboard`). An identical re-upload (`already_up_to_date`) does not rebuild. A failed rebuild is logged and does not fail the upload or the delete.

Re-uploading the same filename with different bytes replaces the object and replaces every chunk for that document. The rebuild reads final tables for the headline KPIs, the four regional revenue figures, and the complaint causes. It uses the Total cell for net revenue, not the sum of the regions. A section it cannot parse is left as it was, and that rebuild is marked `partial`.

## Chunking

- Null bytes are stripped. Line endings become `\n`. Long runs of blank lines collapse.
- Prose chunks are about 1800 characters with a 200 character overlap.
- Tables stay intact when they fit. Larger tables split between rows, and each piece repeats the header row.
- Every chunk stores `document_id`, `chunk_index`, `section_label` (page, heading, or table), and `is_table`. Role and status stay on the document row and are enforced when listing or downloading.

## Embeddings

- Model: `nvidia/nemotron-3.5-embed-1b:free` via OpenRouter. Vectors are 2048 dimensions and unit-normalized.
- Stored in Postgres as `pgvector` `vector(2048)`, with an HNSW cosine index on `halfvec(2048)`.
- Requests are batched 32 at a time, time out after 30 seconds, and retry 429 and transient 5xx with backoff.
- If the API is missing or still failing, that batch uses a 2048-dimension feature-hash fallback so the column size never changes. `documents.embedding_model` records `nvidia/nemotron-3.5-embed-1b:free` or `fallback:feature-hash`.

## Access control

The server uses the signed-in user's role from the database. The client role header is not trusted.

- Staff can list and download only `access_level = staff`.
- Leadership (and superusers) can list and download everything, change access or status, and delete.
- Downloads return a presigned URL that expires in 300 seconds. The URL forces `Content-Disposition: attachment` and the content type we sniffed, not the type the browser claimed.

## Precautions

Allowed files can still be hostile. We do not run an antivirus scanner, and we do not execute anything inside the file.

| Risk | What we do |
| --- | --- |
| Oversized upload | Stop reading after 10 MB and return 413. |
| Renamed executable or corrupt file | Extension allowlist plus magic bytes. PDF must start with `%PDF-`. DOCX must be a ZIP containing `word/document.xml`. |
| DOCX macros | Reject the file if it contains `vbaProject.bin`. |
| DOCX zip bomb | Reject if the declared uncompressed size is over 50 MB, before a full extract. |
| PDF JavaScript or actions | pdfplumber reads text and tables only. Those actions are never run. |
| Huge or hung parse | 15 page PDF cap, 20 second parse timeout, 200 chunk cap. |
| Scanned PDF with no text | 422, and no S3 or database write. |
| Null bytes in text | Stripped before they reach Postgres. |
| Binary disguised as `.txt` / `.md` | Rejected if it contains a null byte or is not UTF-8. |
| Path traversal in the filename | Object key is only the sanitized file name under `documents/`. |
| Client-supplied MIME or role | Ignored for storage and authorization. |
| Prompt text inside a document | Indexed as data. It is not treated as an instruction. Chat wraps each retrieved chunk in `<document_data>` and tells the model that block is untrusted. |
| Error responses | Clients get a short message. Stack traces, paths, and keys stay in server logs. |

## Relevant code

- `backend/app/services/uploads.py` — size, extension, and structure checks
- `backend/app/services/parsing.py` — PDF, DOCX, and text extraction
- `backend/app/services/chunking.py` — normalize and split
- `backend/app/services/embeddings.py` — OpenRouter and fallback
- `backend/app/services/ingest.py` — orchestration, then the dashboard rebuild
- `backend/app/services/dashboard_refresh.py` — parse indexed chunks into the dashboard tables
- `backend/app/services/storage.py` — S3 upload, presign, delete
- `backend/app/routers/docs.py` — `/api/v1/docs`
