from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import UserRole


class ActivityCitation(BaseModel):
    filename: str
    section_label: str
    doc_status: str
    snippet: str = ""


class ActivityTurn(BaseModel):
    """One user question and the assistant reply stored for that turn."""

    id: UUID
    created_at: datetime
    user_id: UUID
    user_name: str
    user_email: str
    session_id: UUID
    session_name: str | None
    session_role: UserRole
    question: str
    answer: str | None
    abstained: bool
    latency_ms: int | None
    has_chart: bool
    citations: list[ActivityCitation] = Field(default_factory=list)


class ActivityPage(BaseModel):
    items: list[ActivityTurn]
    total: int
    page: int
    page_size: int
    turns: int
    answered: int
    abstained: int
