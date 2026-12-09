from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select

from app.auth.deps import CurrentUser, DbSession, require_roles
from app.config import get_settings
from app.models.document import Document, DocumentChunk
from app.models.enums import DocAccessLevel, DocStatus, UserRole
from app.models.user import User
from app.schemas.docs import (
    DocumentChunkPreview,
    DocumentContentResponse,
    DocumentPublic,
    DocumentUpdate,
    DocumentUploadResponse,
    DownloadUrlResponse,
)
from app.security import limiter
from app.services.ingest import delete_document_fully, ingest_document
from app.services.storage import get_presigned_download_url
from app.services.uploads import UploadRejected, read_upload_limited, validate_upload

router = APIRouter(prefix="/api/v1/docs", tags=["docs"])

LeadershipUser = Annotated[User, Depends(require_roles(UserRole.LEADERSHIP))]


def _viewer_is_leadership(user: User) -> bool:
    return user.is_superuser or user.default_role == UserRole.LEADERSHIP


def _can_access_document(user: User, doc: Document) -> bool:
    if _viewer_is_leadership(user):
        return True
    return doc.access_level == DocAccessLevel.STAFF


@router.get("", response_model=list[DocumentPublic])
@limiter.limit(get_settings().rate_limit_default)
async def list_documents(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    q: str | None = None,
    access_level: DocAccessLevel | None = None,
    doc_status: DocStatus | None = None,
) -> list[DocumentPublic]:
    """List documents visible to the caller's role (server-enforced RBAC)."""
    stmt = select(Document).order_by(Document.updated_at.desc(), Document.filename)
    if not _viewer_is_leadership(current_user):
        stmt = stmt.where(Document.access_level == DocAccessLevel.STAFF)
    if access_level is not None:
        if not _viewer_is_leadership(current_user) and access_level != DocAccessLevel.STAFF:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff cannot list leadership documents",
            )
        stmt = stmt.where(Document.access_level == access_level)
    if doc_status is not None:
        stmt = stmt.where(Document.doc_status == doc_status)
    if q and q.strip():
        needle = f"%{q.strip().lower()}%"
        stmt = stmt.where(Document.filename.ilike(needle))

    result = await db.execute(stmt)
    return [DocumentPublic.model_validate(d) for d in result.scalars().all()]


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(get_settings().rate_limit_upload)
async def upload_document(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    file: UploadFile = File(...),
    access_level: DocAccessLevel = Form(DocAccessLevel.STAFF),
) -> DocumentUploadResponse:
    settings = get_settings()
    try:
        raw = await read_upload_limited(file, settings.max_request_body_bytes)
        content_type = validate_upload(file.filename or "", raw)
    except UploadRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    requested = access_level # Staff may not force leadership access unless content auto-detects it.
    if (
        not _viewer_is_leadership(current_user)
        and requested == DocAccessLevel.LEADERSHIP
    ):
        requested = DocAccessLevel.STAFF

    try:
        result = await ingest_document(
            db=db,
            filename=file.filename or "",
            file_bytes=raw,
            content_type=content_type,
            uploaded_by_user_id=current_user.id,
            requested_access=requested,
            settings=settings,
        )
    except UploadRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    payload = DocumentUploadResponse.model_validate(result.document)
    payload.replaced = result.replaced
    payload.already_up_to_date = result.already_up_to_date
    return payload


@router.patch("/{doc_id}", response_model=DocumentPublic)
@limiter.limit(get_settings().rate_limit_default)
async def update_document(
    request: Request,
    response: Response,
    db: DbSession,
    _: LeadershipUser,
    doc_id: UUID,
    body: DocumentUpdate,
) -> DocumentPublic:
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No changes submitted",
        )
    if body.access_level is not None:
        doc.access_level = body.access_level
    if body.doc_status is not None:
        if body.doc_status == DocStatus.SUPERSEDED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Use final or draft",
            )
        doc.doc_status = body.doc_status

    await db.commit()
    await db.refresh(doc)
    return DocumentPublic.model_validate(doc)


@router.get("/{doc_id}/download", response_model=DownloadUrlResponse)
@limiter.limit(get_settings().rate_limit_default)
async def download_document(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    doc_id: UUID,
) -> DownloadUrlResponse:
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    if not _can_access_document(current_user, doc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to download this document",
        )

    expires_in = 300
    try:
        url = get_presigned_download_url(
            doc.s3_key,
            expires_in=expires_in,
            filename=doc.filename,
            content_type=doc.content_type,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not prepare the download",
        ) from exc
    return DownloadUrlResponse(url=url, expires_in=expires_in, filename=doc.filename)


@router.get("/{doc_id}/content", response_model=DocumentContentResponse)
@limiter.limit(get_settings().rate_limit_default)
async def view_document_content(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    doc_id: UUID,
) -> DocumentContentResponse:
    """Return extracted chunks (and inline URL for PDFs) so the UI can preview the file."""
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    if not _can_access_document(current_user, doc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this document",
        )

    chunks_res = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    chunks = [DocumentChunkPreview.model_validate(c) for c in chunks_res.scalars().all()]

    inline_url: str | None = None
    if doc.content_type == "application/pdf":
        try:
            inline_url = get_presigned_download_url(
                doc.s3_key,
                expires_in=300,
                filename=doc.filename,
                content_type=doc.content_type,
                disposition="inline",
            )
        except Exception:
            inline_url = None

    return DocumentContentResponse(
        id=doc.id,
        filename=doc.filename,
        content_type=doc.content_type,
        file_size_bytes=doc.file_size_bytes,
        access_level=doc.access_level,
        doc_status=doc.doc_status,
        chunk_count=doc.chunk_count,
        inline_url=inline_url,
        chunks=chunks,
    )


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(get_settings().rate_limit_default)
async def delete_document(
    request: Request,
    response: Response,
    db: DbSession,
    _: LeadershipUser,
    doc_id: UUID,
) -> None:
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await delete_document_fully(db=db, doc=doc)
