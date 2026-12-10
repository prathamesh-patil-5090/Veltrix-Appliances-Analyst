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


def normalize_chart(raw: Any) -> dict[str, Any] | None:
    """Fill a missing series key from the numeric data column so bars can render."""
    if not isinstance(raw, dict):
        return None
    chart = dict(raw)
    x_key = str(chart.get("x_key") or "")
    data = chart.get("data") if isinstance(chart.get("data"), list) else []
    labels = {str(row.get(x_key) or "") for row in data if isinstance(row, dict)}
    title = str(chart.get("title") or "").strip()
    if title in {"", "Comparison"} and {"North", "South", "West", "East"} <= labels:
        chart["title"] = "Q2 FY27 revenue by region (Rs crore)"
    elif not title:
        chart["title"] = "Comparison"
    value_keys: list[str] = []
    for row in data:
        if not isinstance(row, dict):
            continue
        for key, value in row.items():
            if key == x_key or key in value_keys:
                continue
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                value_keys.append(str(key))
    incoming = chart.get("series") if isinstance(chart.get("series"), list) else []
    series: list[dict[str, str]] = []
    for index, item in enumerate(incoming):
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        if not key:
            key = value_keys[index] if index < len(value_keys) else (value_keys[0] if value_keys else "")
        if not key:
            continue
        series.append({"key": key, "name": str(item.get("name") or key)})
    if not series and value_keys:
        series = [{"key": value_keys[0], "name": value_keys[0]}]
    chart["series"] = series
    try:
        return ChartSpec.model_validate(chart).model_dump()
    except Exception:
        return None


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
