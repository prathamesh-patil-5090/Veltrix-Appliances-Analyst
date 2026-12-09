from __future__ import annotations

import hashlib
import logging
import re
from pathlib import PurePosixPath
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings, get_settings
from app.models.document import Document, DocumentChunk
from app.models.enums import DocAccessLevel, DocStatus
from app.services.chunking import chunk_blocks
from app.services.embeddings import embed_texts
from app.services.parsing import parse_document
from app.services.storage import delete_file_from_s3, upload_file_to_s3

logger = logging.getLogger(__name__)

RESTRICTED_RE = re.compile(
    r"RESTRICTED\s*:\s*Leadership\s+only",
    re.IGNORECASE,
)
DRAFT_RE = re.compile(r"\bDRAFT\b|\bv0\.", re.IGNORECASE)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_object_key(filename: str) -> str:
    safe = PurePosixPath(filename.replace("\\", "/")).name
    safe = re.sub(r"[^\w.\- ]+", "_", safe).strip() or "document.bin"
    return f"documents/{safe}"


def detect_access_and_status(
    filename: str,
    file_bytes: bytes,
    requested_access: DocAccessLevel | None,
) -> tuple[DocAccessLevel, DocStatus]:
    sample = file_bytes[:64_000].decode("utf-8", errors="ignore")
    haystack = f"{filename}\n{sample}"

    access = requested_access or DocAccessLevel.STAFF
    if RESTRICTED_RE.search(haystack):
        access = DocAccessLevel.LEADERSHIP

    status = DocStatus.FINAL
    if DRAFT_RE.search(haystack):
        status = DocStatus.DRAFT
    return access, status


def guess_content_type(filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return "application/pdf"
    if lower.endswith(".docx"):
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    if lower.endswith(".md"):
        return "text/markdown"
    if lower.endswith(".txt"):
        return "text/plain"
    return "application/octet-stream"


async def ingest_document(
    *,
    db: AsyncSession,
    filename: str,
    file_bytes: bytes,
    uploaded_by_user_id: UUID | None,
    requested_access: DocAccessLevel | None = None,
    settings: Settings | None = None,
) -> Document:
    """Upload to S3, parse/chunk/embed, and upsert Document + chunks by s3_key."""
    cfg = settings or get_settings()
    digest = sha256_bytes(file_bytes)
    object_key = build_object_key(filename)
    access, status = detect_access_and_status(filename, file_bytes, requested_access)
    content_type = guess_content_type(filename)

    existing = await db.execute(
        select(Document)
        .where(Document.s3_key == object_key)
        .options(selectinload(Document.chunks))
    )
    doc = existing.scalar_one_or_none()

    # Same key + same hash → no re-ingest; still refresh metadata fields
    if doc is not None and doc.content_sha256 == digest:
        doc.filename = filename
        doc.file_size_bytes = len(file_bytes)
        doc.access_level = access
        doc.doc_status = status
        doc.content_type = content_type
        await db.commit()
        await db.refresh(doc)
        return doc

    upload_file_to_s3(
        file_bytes,
        object_key,
        content_type,
        settings=cfg,
    )

    blocks = parse_document(filename, file_bytes)
    text_chunks = chunk_blocks(blocks)
    embeddings = await embed_texts([c.content for c in text_chunks], settings=cfg)

    if doc is None:
        doc = Document(
            filename=filename,
            s3_key=object_key,
            content_type=content_type,
            file_size_bytes=len(file_bytes),
            access_level=access,
            doc_status=status,
            content_sha256=digest,
            uploaded_by_user_id=uploaded_by_user_id,
            chunk_count=0,
        )
        db.add(doc)
        await db.flush()
    else:
        # Replace prior chunks cleanly on content change
        await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        doc.filename = filename
        doc.content_type = content_type
        doc.file_size_bytes = len(file_bytes)
        doc.access_level = access
        doc.doc_status = status
        doc.content_sha256 = digest
        doc.uploaded_by_user_id = uploaded_by_user_id

    for chunk, vector in zip(text_chunks, embeddings, strict=False):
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
    # If embedding count lagged, still store remaining text without vectors
    if len(embeddings) < len(text_chunks):
        for chunk in text_chunks[len(embeddings) :]:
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
    return doc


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
    try:
        delete_file_from_s3(key, settings=cfg)
    except Exception:
        logger.exception("S3 delete failed for %s (DB row already removed)", key)
