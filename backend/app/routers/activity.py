"""Read-only audit of analyst questions and answers for leadership."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import aliased

from app.auth.deps import DbSession, require_roles
from app.config import get_settings
from app.models.chat import ChatMessage, ChatSession, MessageCitation
from app.models.enums import SenderRole, UserRole
from app.models.user import User
from app.schemas.activity import ActivityCitation, ActivityPage, ActivityTurn
from app.security import limiter

router = APIRouter(prefix="/api/v1/activity", tags=["activity"])

LeadershipUser = Annotated[User, Depends(require_roles(UserRole.LEADERSHIP))]

UserMsg = aliased(ChatMessage)
AsstMsg = aliased(ChatMessage)


def _day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=UTC)


def _day_end(value: date) -> datetime:
    return datetime.combine(value, time.max, tzinfo=UTC)


def _conditions(
    *,
    q: str | None,
    role: UserRole | None,
    start: date | None,
    end: date | None,
    outcome: Literal["answered", "abstained"] | None,
) -> list:
    conds: list = [UserMsg.sender_role == SenderRole.USER]
    if role is not None:
        conds.append(ChatSession.active_role == role)
    if start is not None:
        conds.append(UserMsg.created_at >= _day_start(start))
    if end is not None:
        conds.append(UserMsg.created_at <= _day_end(end))
    if q and q.strip():
        needle = f"%{q.strip()}%"
        conds.append(
            or_(
                UserMsg.content.ilike(needle),
                AsstMsg.content.ilike(needle),
                User.full_name.ilike(needle),
                User.email.ilike(needle),
                ChatSession.session_name.ilike(needle),
            )
        )
    if outcome == "abstained":
        conds.append(AsstMsg.abstained.is_(True))
    elif outcome == "answered":
        conds.append(and_(AsstMsg.id.is_not(None), AsstMsg.abstained.is_(False)))
    return conds


def _joined():
    return (
        select(UserMsg, AsstMsg, ChatSession, User)
        .join(ChatSession, ChatSession.id == UserMsg.session_id)
        .join(User, User.id == ChatSession.user_id)
        .outerjoin(
            AsstMsg,
            and_(
                AsstMsg.session_id == UserMsg.session_id,
                AsstMsg.turn_index == UserMsg.turn_index + 1,
                AsstMsg.sender_role == SenderRole.ASSISTANT,
            ),
        )
    )


@router.get("", response_model=ActivityPage)
@limiter.limit(get_settings().rate_limit_default)
async def list_activity(
    request: Request,
    response: Response,
    db: DbSession,
    _: LeadershipUser,
    q: str | None = None,
    role: UserRole | None = None,
    outcome: Literal["answered", "abstained"] | None = None,
    start: date | None = None,
    end: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=50),
) -> ActivityPage:
    """List analyst turns across users. Leadership and superusers only."""
    shared = _conditions(q=q, role=role, start=start, end=end, outcome=None)
    filtered = _conditions(q=q, role=role, start=start, end=end, outcome=outcome)

    summary = (
        await db.execute(
            select(
                func.count(),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(AsstMsg.id.is_not(None), AsstMsg.abstained.is_(False)),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(case((AsstMsg.abstained.is_(True), 1), else_=0)),
                    0,
                ),
            )
            .select_from(UserMsg)
            .join(ChatSession, ChatSession.id == UserMsg.session_id)
            .join(User, User.id == ChatSession.user_id)
            .outerjoin(
                AsstMsg,
                and_(
                    AsstMsg.session_id == UserMsg.session_id,
                    AsstMsg.turn_index == UserMsg.turn_index + 1,
                    AsstMsg.sender_role == SenderRole.ASSISTANT,
                ),
            )
            .where(*shared)
        )
    ).one()
    turns = int(summary[0])
    answered = int(summary[1])
    abstained = int(summary[2])

    total = int(
        (
            await db.execute(
                select(func.count())
                .select_from(UserMsg)
                .join(ChatSession, ChatSession.id == UserMsg.session_id)
                .join(User, User.id == ChatSession.user_id)
                .outerjoin(
                    AsstMsg,
                    and_(
                        AsstMsg.session_id == UserMsg.session_id,
                        AsstMsg.turn_index == UserMsg.turn_index + 1,
                        AsstMsg.sender_role == SenderRole.ASSISTANT,
                    ),
                )
                .where(*filtered)
            )
        ).scalar_one()
    )

    rows = (
        await db.execute(
            _joined()
            .where(*filtered)
            .order_by(UserMsg.created_at.desc(), UserMsg.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    assistant_ids = [assistant.id for _, assistant, _, _ in rows if assistant is not None]
    citations_by_message: dict[UUID, list[ActivityCitation]] = defaultdict(list)
    if assistant_ids:
        cite_rows = (
            await db.execute(
                select(MessageCitation)
                .where(MessageCitation.message_id.in_(assistant_ids))
                .order_by(MessageCitation.document_filename, MessageCitation.section_label)
            )
        ).scalars().all()
        for cite in cite_rows:
            citations_by_message[cite.message_id].append(
                ActivityCitation(
                    filename=cite.document_filename,
                    section_label=cite.section_label,
                    doc_status=cite.doc_status,
                    snippet=cite.snippet or "",
                )
            )

    items: list[ActivityTurn] = []
    for question, assistant, session, user in rows:
        items.append(
            ActivityTurn(
                id=question.id,
                created_at=question.created_at,
                user_id=user.id,
                user_name=user.full_name,
                user_email=user.email,
                session_id=session.id,
                session_name=session.session_name,
                session_role=UserRole(str(session.active_role)),
                question=question.content,
                answer=assistant.content if assistant is not None else None,
                abstained=bool(assistant.abstained) if assistant is not None else False,
                latency_ms=assistant.latency_ms if assistant is not None else None,
                has_chart=bool(assistant is not None and assistant.chart_payload),
                citations=citations_by_message.get(assistant.id, []) if assistant is not None else [],
            )
        )

    return ActivityPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        turns=turns,
        answered=answered,
        abstained=abstained,
    )
