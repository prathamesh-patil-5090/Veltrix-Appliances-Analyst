from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DocAccessLevel, DocStatus


class DocumentPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    s3_key: str
    content_type: str
    file_size_bytes: int
    access_level: DocAccessLevel
    doc_status: DocStatus
    content_sha256: str
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class DocumentUploadResponse(DocumentPublic):
    replaced: bool = False
    already_up_to_date: bool = False


class DocumentListResponse(BaseModel):
    items: list[DocumentPublic]
    total: int
    page: int
    page_size: int
    total_pages: int


class DocumentUpdate(BaseModel):
    access_level: DocAccessLevel | None = None
    doc_status: DocStatus | None = Field(
        default=None,
        description="Only final or draft via this endpoint",
    )


class DownloadUrlResponse(BaseModel):
    url: str
    expires_in: int
    filename: str


class DocumentChunkPreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chunk_index: int
    section_label: str | None = None
    is_table: bool = False
    content: str


class DocumentContentResponse(BaseModel):
    id: UUID
    filename: str
    content_type: str
    file_size_bytes: int
    access_level: DocAccessLevel
    doc_status: DocStatus
    chunk_count: int
    inline_url: str | None = None
    chunks: list[DocumentChunkPreview]
