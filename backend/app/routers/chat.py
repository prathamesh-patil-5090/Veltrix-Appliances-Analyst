from __future__ import annotations

import asyncio
import io
import json
import re
from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.auth.deps import CurrentUser, DbSession
from app.config import get_settings
from app.models.chat import ChatMessage, ChatSession, MessageCitation
from app.models.enums import ExportFormat, SenderRole, UserRole
from app.models.export import ExportReport
from app.models.user import User
from app.schemas.chat import (
    AskRequest,
    AskResponse,
    ChartSpec,
    CitationOut,
    normalize_chart,
    CreateSessionRequest,
    EditQuestionRequest,
    MessageOut,
    RegenerateRequest,
    RenameSessionRequest,
    SessionDetail,
    SessionListResponse,
    SessionResponse,
)
from app.security import limiter
from app.services.analyst_agent import run_analyst

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


def _viewer_is_leadership(user: User) -> bool:
    return user.is_superuser or user.default_role == UserRole.LEADERSHIP


def _resolve_role(user: User, requested: str) -> UserRole:
    role = UserRole(requested)
    if role == UserRole.LEADERSHIP and not _viewer_is_leadership(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff cannot open a leadership analyst session",
        )
    return role


def _citation_out(row: MessageCitation) -> CitationOut:
    return CitationOut(
        chunk_id=str(row.chunk_id),
        filename=row.document_filename,
        section_label=row.section_label,
        doc_status=row.doc_status,
        snippet=row.snippet,
    )


def _chart_out(payload: dict | None) -> ChartSpec | None:
    normalized = normalize_chart(payload)
    if normalized is None:
        return None
    return ChartSpec.model_validate(normalized)


def _session_response(session: ChatSession) -> SessionResponse:
    return SessionResponse(
        session_id=session.id,
        role=str(session.active_role),
        session_name=session.session_name,
        created_at=session.created_at,
        last_active_at=session.last_active_at,
    )


def _detail(session: ChatSession) -> SessionDetail:
    messages = sorted(session.messages, key=lambda item: item.turn_index)
    base = _session_response(session)
    return SessionDetail(**base.model_dump(), messages=[_message_out(item) for item in messages])


def _title_from_question(question: str) -> str:
    text = " ".join(question.split())
    if len(text) <= 80:
        return text
    return text[:79].rstrip() + "…"


def _message_out(row: ChatMessage) -> MessageOut:
    return MessageOut(
        id=row.id,
        turn_index=row.turn_index,
        sender_role=str(row.sender_role),
        content=row.content,
        latency_ms=row.latency_ms,
        abstained=row.abstained,
        chart=_chart_out(row.chart_payload),
        citations=[_citation_out(item) for item in row.citations],
        created_at=row.created_at,
    )


async def _owned_session(db: DbSession, user: User, session_id: UUID) -> ChatSession:
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.user_id == user.id)
        .options(
            selectinload(ChatSession.messages).selectinload(ChatMessage.citations),
            selectinload(ChatSession.export_reports),
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat session not found")
    return session


@router.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(get_settings().rate_limit_chat)
async def create_session(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    body: CreateSessionRequest,
) -> SessionResponse:
    role = _resolve_role(current_user, body.role)
    session = ChatSession(user_id=current_user.id, active_role=role)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return _session_response(session)


@router.get("/sessions", response_model=SessionListResponse)
@limiter.limit(get_settings().rate_limit_default)
async def list_sessions(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    q: str | None = None,
    role: str | None = None,
) -> SessionListResponse:
    stmt = select(ChatSession).where(ChatSession.user_id == current_user.id)
    if role:
        resolved = _resolve_role(current_user, role)
        stmt = stmt.where(ChatSession.active_role == resolved)
    if q and q.strip():
        stmt = stmt.where(ChatSession.session_name.ilike(f"%{q.strip()}%"))
    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    total_pages = max(1, ceil(total / page_size)) if total else 1
    rows = (
        await db.execute(
            stmt.order_by(ChatSession.last_active_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return SessionListResponse(
        items=[_session_response(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.patch("/sessions/{session_id}", response_model=SessionResponse)
@limiter.limit(get_settings().rate_limit_default)
async def rename_session(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    session_id: UUID,
    body: RenameSessionRequest,
) -> SessionResponse:
    session = await _owned_session(db, current_user, session_id)
    session.session_name = " ".join(body.session_name.split())[:160]
    session.last_active_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(session)
    return _session_response(session)


@router.get("/sessions/{session_id}", response_model=SessionDetail)
@limiter.limit(get_settings().rate_limit_default)
async def get_session(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    session_id: UUID,
) -> SessionDetail:
    session = await _owned_session(db, current_user, session_id)
    return _detail(session)


@router.post("/ask", response_model=AskResponse)
@limiter.limit(get_settings().rate_limit_chat)
async def ask(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    body: AskRequest,
) -> AskResponse:
    role = _resolve_role(current_user, body.role)
    session = await _owned_session(db, current_user, body.session_id)
    if session.active_role != role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session role does not match the requested role",
        )

    prior = sorted(session.messages, key=lambda item: item.turn_index)
    history = [(str(item.sender_role), item.content) for item in prior]
    next_index = (prior[-1].turn_index + 1) if prior else 0
    user_message = ChatMessage(
        session_id=session.id,
        turn_index=next_index,
        sender_role=SenderRole.USER,
        content=body.question.strip(),
    )
    db.add(user_message)
    await db.flush()

    started = datetime.now(UTC)
    result = await run_analyst(
        db=db,
        question=user_message.content,
        role=role,
        history=history,
    )
    latency_ms = int((datetime.now(UTC) - started).total_seconds() * 1000)

    assistant = ChatMessage(
        session_id=session.id,
        turn_index=next_index + 1,
        sender_role=SenderRole.ASSISTANT,
        content=result.answer,
        latency_ms=latency_ms,
        abstained=result.abstained,
        chart_payload=result.chart,
    )
    db.add(assistant)
    await db.flush()
    for citation in result.citations:
        db.add(
            MessageCitation(
                message_id=assistant.id,
                chunk_id=UUID(citation.chunk_id),
                document_filename=citation.filename,
                section_label=citation.section_label or "",
                doc_status=citation.doc_status,
                snippet=citation.snippet,
            )
        )
    if not session.session_name:
        session.session_name = _title_from_question(user_message.content)
    session.last_active_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(assistant)

    return AskResponse(
        message_id=assistant.id,
        answer=assistant.content,
        citations=result.citations,
        chart=_chart_out(assistant.chart_payload),
        abstained=assistant.abstained,
        latency_ms=latency_ms,
    )


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _chunk_answer_for_stream(text: str, words_per_chunk: int = 3) -> list[str]:
    """Split markdown answer into small word-preserving pieces for smooth SSE playback."""
    parts = re.findall(r"\S+\s*", text)
    if not parts:
        return [text] if text else []
    return [
        "".join(parts[i : i + words_per_chunk])
        for i in range(0, len(parts), words_per_chunk)
    ]


@router.post("/ask/stream")
@limiter.limit(get_settings().rate_limit_chat)
async def ask_stream(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    body: AskRequest,
) -> StreamingResponse:
    role = _resolve_role(current_user, body.role)
    session = await _owned_session(db, current_user, body.session_id)
    if session.active_role != role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session role does not match the requested role",
        )

    prior = sorted(session.messages, key=lambda item: item.turn_index)
    history = [(str(item.sender_role), item.content) for item in prior]
    next_index = (prior[-1].turn_index + 1) if prior else 0
    question_text = body.question.strip()

    async def event_generator():
        queue: asyncio.Queue[tuple[str, dict] | None] = asyncio.Queue()

        async def emit_status(step: str, label: str) -> None:
            await queue.put(("status", {"step": step, "label": label}))

        user_message = ChatMessage(
            session_id=session.id,
            turn_index=next_index,
            sender_role=SenderRole.USER,
            content=question_text,
        )
        db.add(user_message)
        await db.flush()

        started = datetime.now(UTC)

        async def _run():
            try:
                return await run_analyst(
                    db=db,
                    question=question_text,
                    role=role,
                    history=history,
                    on_status=emit_status,
                )
            finally:
                await queue.put(None)

        task = asyncio.create_task(_run())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                ev, data = item
                yield _sse_event(ev, data)

            result = await task
            latency_ms = int((datetime.now(UTC) - started).total_seconds() * 1000)

            assistant = ChatMessage(
                session_id=session.id,
                turn_index=next_index + 1,
                sender_role=SenderRole.ASSISTANT,
                content=result.answer,
                latency_ms=latency_ms,
                abstained=result.abstained,
                chart_payload=result.chart,
            )
            db.add(assistant)
            await db.flush()
            for citation in result.citations:
                db.add(
                    MessageCitation(
                        message_id=assistant.id,
                        chunk_id=UUID(citation.chunk_id),
                        document_filename=citation.filename,
                        section_label=citation.section_label or "",
                        doc_status=citation.doc_status,
                        snippet=citation.snippet,
                    )
                )
            if not session.session_name:
                session.session_name = _title_from_question(question_text)
            session.last_active_at = datetime.now(UTC)
            await db.commit()
            await db.refresh(assistant)

            for piece in _chunk_answer_for_stream(result.answer):
                yield _sse_event("delta", {"text": piece})
                await asyncio.sleep(0.018)

            done_payload = AskResponse(
                message_id=assistant.id,
                answer=assistant.content,
                citations=result.citations,
                chart=_chart_out(assistant.chart_payload),
                abstained=assistant.abstained,
                latency_ms=latency_ms,
            ).model_dump(mode="json")
            yield _sse_event("done", done_payload)
        except Exception as exc:
            if not task.done():
                task.cancel()
            yield _sse_event("error", {"detail": str(exc) or "The analyst could not answer that"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _replace_from_user_turn(
    db: DbSession,
    session: ChatSession,
    user_message: ChatMessage,
    question: str,
    role,
) -> SessionDetail:
    """Drop every turn after this user message and answer the question again."""
    user_message.content = question.strip()
    later = [item for item in session.messages if item.turn_index > user_message.turn_index]
    for item in later:
        await db.delete(item)
    await db.flush()
    history = [
        (str(item.sender_role), item.content)
        for item in sorted(session.messages, key=lambda row: row.turn_index)
        if item.turn_index < user_message.turn_index and item.id not in {row.id for row in later}
    ]
    started = datetime.now(UTC)
    result = await run_analyst(db=db, question=user_message.content, role=role, history=history)
    latency_ms = int((datetime.now(UTC) - started).total_seconds() * 1000)
    assistant = ChatMessage(
        session_id=session.id,
        turn_index=user_message.turn_index + 1,
        sender_role=SenderRole.ASSISTANT,
        content=result.answer,
        latency_ms=latency_ms,
        abstained=result.abstained,
        chart_payload=result.chart,
    )
    db.add(assistant)
    await db.flush()
    for citation in result.citations:
        db.add(
            MessageCitation(
                message_id=assistant.id,
                chunk_id=UUID(citation.chunk_id),
                document_filename=citation.filename,
                section_label=citation.section_label or "",
                doc_status=citation.doc_status,
                snippet=citation.snippet,
            )
        )
    if user_message.turn_index == 0:
        session.session_name = _title_from_question(user_message.content)
    session.last_active_at = datetime.now(UTC)
    await db.commit()
    result_session = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session.id)
        .options(
            selectinload(ChatSession.messages).selectinload(ChatMessage.citations),
            selectinload(ChatSession.export_reports),
        )
    )
    return _detail(result_session.scalar_one())


@router.post("/edit", response_model=SessionDetail)
@limiter.limit(get_settings().rate_limit_chat)
async def edit_question(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    body: EditQuestionRequest,
) -> SessionDetail:
    role = _resolve_role(current_user, body.role)
    session = await _owned_session(db, current_user, body.session_id)
    if session.active_role != role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Session role does not match the requested role")
    user_message = next((item for item in session.messages if item.id == body.message_id), None)
    if user_message is None or user_message.sender_role != SenderRole.USER:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User message not found")
    return await _replace_from_user_turn(db, session, user_message, body.question, role)


@router.post("/regenerate", response_model=SessionDetail)
@limiter.limit(get_settings().rate_limit_chat)
async def regenerate_answer(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    body: RegenerateRequest,
) -> SessionDetail:
    role = _resolve_role(current_user, body.role)
    session = await _owned_session(db, current_user, body.session_id)
    if session.active_role != role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Session role does not match the requested role")
    assistant = next((item for item in session.messages if item.id == body.message_id), None)
    if assistant is None or assistant.sender_role != SenderRole.ASSISTANT:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assistant message not found")
    user_message = next(
        (
            item
            for item in sorted(session.messages, key=lambda row: row.turn_index, reverse=True)
            if item.sender_role == SenderRole.USER and item.turn_index < assistant.turn_index
        ),
        None,
    )
    if user_message is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No question to regenerate")
    return await _replace_from_user_turn(db, session, user_message, user_message.content, role)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(get_settings().rate_limit_default)
async def delete_session(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    session_id: UUID,
) -> None:
    session = await _owned_session(db, current_user, session_id)
    await db.delete(session)
    await db.commit()


def _excel_text(value: object) -> object:
    """Stop a cell that starts with a formula trigger from executing in Excel."""
    if not isinstance(value, str) or not value:
        return value
    if value[0] in "=+-@\t\r":
        return f"'{value}"
    return value


def _fit_sheet(sheet, widths: dict[str, float], header_row: int = 1) -> None:
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    wrap = Alignment(wrap_text=True, vertical="top")
    for row in sheet.iter_rows():
        longest = 1
        for cell in row:
            cell.alignment = wrap
            text = "" if cell.value is None else str(cell.value)
            longest = max(longest, text.count("\n") + 1, (len(text) // 80) + 1)
        if row[0].row == header_row:
            for cell in row:
                cell.font = Font(bold=True)
        else:
            sheet.row_dimensions[row[0].row].height = min(120, 16 * longest)
    sheet.freeze_panes = f"A{header_row + 1}"
    last_column = get_column_letter(sheet.max_column)
    sheet.auto_filter.ref = f"A{header_row}:{last_column}{sheet.max_row}"


def _qa_rows(messages: list[ChatMessage]) -> list[list[object]]:
    rows: list[list[object]] = []
    question: ChatMessage | None = None
    number = 0
    for item in messages:
        if str(item.sender_role) == SenderRole.USER:
            if question is not None:
                number += 1
                rows.append([number, _excel_text(question.content), "", "no", "", ""])
            question = item
            continue
        number += 1
        sources = "; ".join(
            f"{cite.document_filename} ({cite.doc_status})" for cite in item.citations
        )
        rows.append(
            [
                number,
                _excel_text(question.content if question is not None else ""),
                _excel_text(item.content),
                "yes" if item.abstained else "no",
                item.latency_ms if item.latency_ms is not None else "",
                _excel_text(sources),
            ]
        )
        question = None
    if question is not None:
        number += 1
        rows.append([number, _excel_text(question.content), "", "no", "", ""])
    return rows


@router.get("/sessions/{session_id}/export")
@limiter.limit(get_settings().rate_limit_report)
async def export_session(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
    session_id: UUID,
) -> Response:
    session = await _owned_session(db, current_user, session_id)
    messages = sorted(session.messages, key=lambda item: item.turn_index)

    workbook = Workbook()
    brief = workbook.active
    brief.title = "Executive Brief"
    brief.append(["Field", "Value"])
    brief.append(["Role", str(session.active_role)])
    brief.append(["Exported at", datetime.now(UTC).isoformat()])
    brief.append(["Session", str(session.id)])
    brief.append([])
    brief.append(["Turn", "Speaker", "Message", "Abstained", "Latency ms"])
    for item in messages:
        brief.append(
            [
                item.turn_index,
                str(item.sender_role),
                _excel_text(item.content),
                "yes" if item.abstained else "no",
                item.latency_ms if item.latency_ms is not None else "",
            ]
        )
    _fit_sheet(brief, {"A": 18, "B": 22, "C": 88, "D": 14, "E": 14}, header_row=6)

    chat = workbook.create_sheet("Chat", 0)
    chat.append(["#", "Question", "Answer", "Abstained", "Latency ms", "Sources"])
    for row in _qa_rows(messages):
        chat.append(row)
    _fit_sheet(chat, {"A": 6, "B": 48, "C": 88, "D": 14, "E": 14, "F": 42})
    workbook.active = chat

    audit = workbook.create_sheet("Citations Audit")
    audit.append(["Message index", "Document filename", "Section", "Status", "Snippet"])
    for item in messages:
        for citation in item.citations:
            audit.append(
                [
                    item.turn_index,
                    citation.document_filename,
                    _excel_text(citation.section_label),
                    citation.doc_status,
                    _excel_text(citation.snippet),
                ]
            )
    _fit_sheet(audit, {"A": 16, "B": 36, "C": 28, "D": 14, "E": 72})

    db.add(
        ExportReport(
            session_id=session.id,
            user_id=current_user.id,
            role_at_export=session.active_role,
            file_format=ExportFormat.XLSX,
        )
    )
    await db.commit()

    buffer = io.BytesIO()
    workbook.save(buffer)
    filename = f"veltrix-analyst-{session.id}.xlsx"
    return Response(
        content=buffer.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
