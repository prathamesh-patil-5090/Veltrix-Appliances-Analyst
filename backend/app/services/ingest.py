from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.models.document import Document, DocumentChunk
from app.models.enums import DocAccessLevel, DocStatus
from app.services.chunking import MAX_CHUNKS, chunk_blocks
from app.services.embeddings import embed_texts
from app.services.parsing import ParseLimitError, parse_document
from app.services.storage import delete_file_from_s3, upload_file_to_s3
from app.services.uploads import UploadRejected

logger = logging.getLogger(__name__)


async def _refresh_dashboard_quietly(db: AsyncSession) -> None:
    """Keep a failed rebuild from failing the upload or delete that triggered it."""
    try:
        from app.services.dashboard_refresh import refresh_dashboard

        await refresh_dashboard(db)
    except Exception:
        logger.exception("dashboard refresh failed")

PARSE_TIMEOUT_SECONDS = 20
MIN_EXTRACTED_CHARS = 40

RESTRICTED_RE = re.compile(
    r"RESTRICTED\s*:\s*Leadership\s+only",
    re.IGNORECASE,
)
DRAFT_RE = re.compile(r"\bDRAFT\b|\bv0\.", re.IGNORECASE)


@dataclass
class IngestResult:
    document: Document
    replaced: bool
    already_up_to_date: bool


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_object_key(filename: str) -> str:
    safe = PurePosixPath(filename.replace("\\", "/")).name
    safe = re.sub(r"[^\w.\- ]+", "_", safe).strip() or "document.bin"
    return f"documents/{safe}"


def detect_access_and_status(
    filename: str,
    extracted_text: str,
    requested_access: DocAccessLevel | None,
) -> tuple[DocAccessLevel, DocStatus]:
    """Classify from the filename and parsed text, not the raw file bytes."""
    haystack = f"{filename}\n{extracted_text[:64_000]}"
    access = requested_access or DocAccessLevel.STAFF
    if RESTRICTED_RE.search(haystack):
        access = DocAccessLevel.LEADERSHIP
    status = DocStatus.FINAL
    if DRAFT_RE.search(haystack):
        status = DocStatus.DRAFT
    return access, status


async def ingest_document(
    *,
    db: AsyncSession,
    filename: str,
    file_bytes: bytes,
    content_type: str,
    uploaded_by_user_id: UUID | None,
    requested_access: DocAccessLevel | None = None,
    settings: Settings | None = None,
) -> IngestResult:
    """Validate, parse, embed, and upsert a document. Raises UploadRejected."""
    cfg = settings or get_settings()
    digest = sha256_bytes(file_bytes)
    object_key = build_object_key(filename)

    existing = await db.execute(select(Document).where(Document.s3_key == object_key))
    doc = existing.scalar_one_or_none()

    if doc is not None and doc.content_sha256 == digest:
        doc.filename = filename
        doc.file_size_bytes = len(file_bytes)
        doc.content_type = content_type
        await db.commit()
        await db.refresh(doc)
        return IngestResult(document=doc, replaced=False, already_up_to_date=True)

    try:
        blocks = await asyncio.wait_for(
            asyncio.to_thread(parse_document, filename, file_bytes),
            timeout=PARSE_TIMEOUT_SECONDS,
        )
    except TimeoutError as exc:
        raise UploadRejected(422, "Parsing timed out") from exc
    except ParseLimitError as exc:
        raise UploadRejected(422, exc.detail) from exc
    except UploadRejected:
        raise
    except Exception as exc:
        logger.exception("document parse failed")
        raise UploadRejected(422, "Could not read this document") from exc

    extracted = "\n".join(block.text for block in blocks).strip()
    if len(extracted) < MIN_EXTRACTED_CHARS:
        raise UploadRejected(422, "Document has too little text to index")

    access, status = detect_access_and_status(filename, extracted, requested_access)
    text_chunks = chunk_blocks(blocks)
    if not text_chunks:
        raise UploadRejected(422, "Document has too little text to index")
    if len(text_chunks) > MAX_CHUNKS:
        raise UploadRejected(422, "Document produces too many chunks")

    try:
        upload_file_to_s3(file_bytes, object_key, content_type, settings=cfg)
    except Exception as exc:
        logger.exception("object storage upload failed")
        raise UploadRejected(502, "Could not store this document") from exc

    embedded = await embed_texts([chunk.content for chunk in text_chunks], settings=cfg)
    vectors = embedded.vectors

    if doc is None:
        doc = Document(
            filename=filename,
            s3_key=object_key,
            content_type=content_type,
            file_size_bytes=len(file_bytes),
            access_level=access,
            doc_status=status,
            content_sha256=digest,
            embedding_model=embedded.model,
            uploaded_by_user_id=uploaded_by_user_id,
            chunk_count=0,
        )
        db.add(doc)
        await db.flush()
        replaced = False
    else:
        await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        doc.filename = filename
        doc.content_type = content_type
        doc.file_size_bytes = len(file_bytes)
        doc.access_level = access
        doc.doc_status = status
        doc.content_sha256 = digest
        doc.embedding_model = embedded.model
        doc.uploaded_by_user_id = uploaded_by_user_id
        replaced = True

    for chunk, vector in zip(text_chunks, vectors, strict=False):
        db.add(
            DocumentChunk(
                document_id=doc.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                section_label=chunk.section_label,
                is_table=chunk.is_table,
                embedding=vector,
            )
        )
    if len(vectors) < len(text_chunks):
        for chunk in text_chunks[len(vectors) :]:
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    section_label=chunk.section_label,
                    is_table=chunk.is_table,
                    embedding=None,
                )
            )

    doc.chunk_count = len(text_chunks)
    await db.commit()
    await db.refresh(doc)
    await _refresh_dashboard_quietly(db)
    return IngestResult(document=doc, replaced=replaced, already_up_to_date=False)


async def delete_document_fully(
    *,
    db: AsyncSession,
    doc: Document,
    settings: Settings | None = None,
) -> None:
    cfg = settings or get_settings()
    key = doc.s3_key
    await db.execute(delete(Document).where(Document.id == doc.id))
    await db.commit()
    await _refresh_dashboard_quietly(db)
    try:
        delete_file_from_s3(key, settings=cfg)
    except Exception:
        logger.exception("object storage delete failed after the database row was removed")
