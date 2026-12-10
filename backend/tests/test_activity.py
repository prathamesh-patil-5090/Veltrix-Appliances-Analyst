from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatMessage, ChatSession, MessageCitation
from app.models.enums import SenderRole, UserRole
from app.models.user import User


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/login/json",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _turn(
    db: AsyncSession,
    *,
    user: User,
    role: UserRole,
    question: str,
    answer: str,
    abstained: bool = False,
    created_at: datetime | None = None,
    session_name: str = "Q2 review",
    filename: str = "q2_business_review.docx",
) -> None:
    when = created_at or datetime.now(UTC)
    session = ChatSession(
        user_id=user.id,
        active_role=role,
        session_name=session_name,
        created_at=when,
        last_active_at=when,
    )
    db.add(session)
    await db.flush()
    user_message = ChatMessage(
        session_id=session.id,
        turn_index=0,
        sender_role=SenderRole.USER,
        content=question,
        created_at=when,
    )
    assistant = ChatMessage(
        session_id=session.id,
        turn_index=1,
        sender_role=SenderRole.ASSISTANT,
        content=answer,
        latency_ms=1200,
        abstained=abstained,
        created_at=when + timedelta(seconds=1),
    )
    db.add_all([user_message, assistant])
    await db.flush()
    db.add(
        MessageCitation(
            message_id=assistant.id,
            chunk_id=assistant.id,
            document_filename=filename,
            section_label="Revenue",
            doc_status="final",
            snippet="Total | 126.0",
        )
    )


@pytest.mark.asyncio
async def test_activity_forbidden_for_staff(
    client: AsyncClient, staff_user: User, admin_user: User, db_session: AsyncSession
) -> None:
    await _turn(
        db_session,
        user=staff_user,
        role=UserRole.STAFF,
        question="What was Q2 revenue?",
        answer="Rs 126.0 crore.",
    )
    await db_session.commit()

    headers = await _login(client, "staff@veltrix.example", "staffpass123")
    res = await client.get("/api/v1/activity", headers=headers)
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_activity_lists_questions_and_filters(
    client: AsyncClient, staff_user: User, admin_user: User, db_session: AsyncSession
) -> None:
    now = datetime.now(UTC)
    await _turn(
        db_session,
        user=staff_user,
        role=UserRole.STAFF,
        question="Did service complaints ease?",
        answer="Complaints rose to 2,210.",
        session_name="Service",
        created_at=now,
    )
    await _turn(
        db_session,
        user=admin_user,
        role=UserRole.LEADERSHIP,
        question="What is East market share?",
        answer="Market share is not in the documents.",
        abstained=True,
        session_name="Strategy",
        filename="strategy_update_september.txt",
        created_at=now - timedelta(days=2),
    )
    await db_session.commit()

    headers = await _login(client, "admin@veltrix.example", "adminpass123")
    all_rows = await client.get("/api/v1/activity", headers=headers)
    assert all_rows.status_code == 200, all_rows.text
    body = all_rows.json()
    assert body["total"] == 2
    assert body["turns"] == 2
    assert body["answered"] == 1
    assert body["abstained"] == 1
    assert body["items"][0]["question"] == "Did service complaints ease?"
    assert body["items"][0]["answer"] == "Complaints rose to 2,210."
    assert body["items"][0]["user_email"] == "staff@veltrix.example"
    assert body["items"][0]["citations"][0]["filename"] == "q2_business_review.docx"
    assert body["items"][0]["citations"][0]["snippet"] == "Total | 126.0"
    assert body["items"][1]["abstained"] is True

    staff_only = await client.get(
        "/api/v1/activity", headers=headers, params={"role": "staff"}
    )
    assert [item["question"] for item in staff_only.json()["items"]] == [
        "Did service complaints ease?"
    ]

    searched = await client.get(
        "/api/v1/activity", headers=headers, params={"q": "market share"}
    )
    assert searched.json()["total"] == 1
    assert searched.json()["items"][0]["user_name"] == "Admin User"

    abstained = await client.get(
        "/api/v1/activity", headers=headers, params={"outcome": "abstained"}
    )
    assert abstained.json()["total"] == 1
    assert abstained.json()["answered"] == 1
    assert abstained.json()["abstained"] == 1

    today = await client.get(
        "/api/v1/activity",
        headers=headers,
        params={"start": now.date().isoformat()},
    )
    assert [item["question"] for item in today.json()["items"]] == [
        "Did service complaints ease?"
    ]

    paged = await client.get(
        "/api/v1/activity", headers=headers, params={"page": 2, "page_size": 1}
    )
    page_body = paged.json()
    assert page_body["total"] == 2
    assert len(page_body["items"]) == 1
    assert page_body["page"] == 2
