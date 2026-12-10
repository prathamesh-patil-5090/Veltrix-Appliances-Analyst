from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    role: Literal["staff", "leadership"] = "staff"


class SessionResponse(BaseModel):
    session_id: UUID
    role: str
    session_name: str | None = None
    created_at: datetime
    last_active_at: datetime | None = None


class AskRequest(BaseModel):
    session_id: UUID
    question: str = Field(min_length=1, max_length=4000)
    role: Literal["staff", "leadership"]


class CitationOut(BaseModel):
    chunk_id: str
    filename: str
    section_label: str
    doc_status: str
    snippet: str


class ChartSpec(BaseModel):
    chart_type: Literal["bar", "line"]
    title: str
    x_key: str
    series: list[dict[str, str]]
    data: list[dict[str, Any]]


class AskResponse(BaseModel):
    message_id: UUID
    answer: str
    citations: list[CitationOut]
    chart: ChartSpec | None
    abstained: bool
    latency_ms: int


class MessageOut(BaseModel):
    id: UUID
    turn_index: int
    sender_role: str
    content: str
    latency_ms: int | None = None
    abstained: bool = False
    chart: ChartSpec | None = None
    citations: list[CitationOut] = Field(default_factory=list)
    created_at: datetime


class SessionDetail(SessionResponse):
    messages: list[MessageOut]


class SessionListResponse(BaseModel):
    items: list[SessionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class RenameSessionRequest(BaseModel):
    session_name: str = Field(min_length=1, max_length=160)


class EditQuestionRequest(BaseModel):
    session_id: UUID
    message_id: UUID
    question: str = Field(min_length=1, max_length=4000)
    role: Literal["staff", "leadership"]


class RegenerateRequest(BaseModel):
    session_id: UUID
    message_id: UUID
    role: Literal["staff", "leadership"]
