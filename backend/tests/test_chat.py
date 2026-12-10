from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document, DocumentChunk
from app.models.enums import DocAccessLevel, DocStatus
from app.models.user import User
from app.services.analyst_agent import calculate, verify_citations
from app.services.embeddings import EmbeddingResult, _deterministic_embedding
from app.services.retrieval import RetrievedChunk


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/login/json",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _fake_embed(texts, settings=None):
    return EmbeddingResult(
        vectors=[_deterministic_embedding(text) for text in texts],
        model="fallback:feature-hash",
    )


@pytest.fixture(autouse=True)
def _offline_analyst(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    get_settings.cache_clear()
    monkeypatch.setattr("app.services.retrieval.embed_texts", _fake_embed)
    yield
    get_settings.cache_clear()


async def _add_doc(
    db: AsyncSession,
    *,
    filename: str,
    content: str,
    access: DocAccessLevel,
    status: DocStatus = DocStatus.FINAL,
) -> DocumentChunk:
    doc = Document(
        filename=filename,
        s3_key=f"documents/{uuid.uuid4()}-{filename}",
        content_type="text/plain",
        file_size_bytes=len(content),
        access_level=access,
        doc_status=status,
        content_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
        chunk_count=1,
    )
    chunk = DocumentChunk(
        document=doc,
        chunk_index=0,
        content=content,
        section_label="Summary",
        is_table=False,
        embedding=_deterministic_embedding(content),
    )
    db.add(doc)
    await db.commit()
    await db.refresh(chunk)
    return chunk


def test_calculate_allows_arithmetic_and_rejects_calls() -> None:
    assert calculate("(126 - 114) / 114 * 100") == pytest.approx(10.526, rel=1e-3)
    with pytest.raises(ValueError):
        calculate("__import__('os').system('echo hi')")
    with pytest.raises(ValueError):
        calculate("revenue + 1")


def test_verify_citations_drops_unknown_ids() -> None:
    chunk_id = uuid.uuid4()
    seen = {
        chunk_id: RetrievedChunk(
            chunk_id=chunk_id,
            document_id=uuid.uuid4(),
            filename="q2_notes.txt",
            section_label="Summary",
            doc_status="final",
            access_level="staff",
            content="Q2 net revenue was 126 crore.",
            score=0.2,
        )
    }
    verified = verify_citations(
        [str(chunk_id), str(uuid.uuid4()), "not-a-uuid"],
        seen,
    )
    assert len(verified) == 1
    assert verified[0].filename == "q2_notes.txt"


@pytest.mark.asyncio
async def test_staff_cannot_open_leadership_session(
    client: AsyncClient,
    staff_user: User,
) -> None:
    headers = await _login(client, "staff@veltrix.example", "staffpass123")
    denied = await client.post(
        "/api/v1/chat/sessions",
        headers=headers,
        json={"role": "leadership"},
    )
    assert denied.status_code == 403


@pytest.mark.asyncio
async def test_ask_is_role_scoped_and_abstains_without_evidence(
    client: AsyncClient,
    staff_user: User,
    admin_user: User,
    db_session: AsyncSession,
) -> None:
    staff_chunk = await _add_doc(
        db_session,
        filename="q2_notes.txt",
        content="Q2 net revenue was 126 crore after the restatement. Compressor failures drove service complaints.",
        access=DocAccessLevel.STAFF,
    )
    await _add_doc(
        db_session,
        filename="east_warehouse.txt",
        content="East warehouse consolidation strategy closes two depots and is restricted to leadership.",
        access=DocAccessLevel.LEADERSHIP,
    )

    staff_headers = await _login(client, "staff@veltrix.example", "staffpass123")
    created = await client.post(
        "/api/v1/chat/sessions",
        headers=staff_headers,
        json={"role": "staff"},
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]

    mismatch = await client.post(
        "/api/v1/chat/ask",
        headers=staff_headers,
        json={
            "session_id": session_id,
            "question": "What is the East warehouse strategy?",
            "role": "leadership",
        },
    )
    assert mismatch.status_code == 403

    hidden = await client.post(
        "/api/v1/chat/ask",
        headers=staff_headers,
        json={
            "session_id": session_id,
            "question": "What is the East warehouse consolidation strategy?",
            "role": "staff",
        },
    )
    assert hidden.status_code == 200, hidden.text
    hidden_body = hidden.json()
    assert hidden_body["abstained"] is True
    assert hidden_body["citations"] == []
    assert "east_warehouse" not in hidden_body["answer"]

    visible = await client.post(
        "/api/v1/chat/ask",
        headers=staff_headers,
        json={
            "session_id": session_id,
            "question": "What was Q2 net revenue?",
            "role": "staff",
        },
    )
    assert visible.status_code == 200, visible.text
    body = visible.json()
    assert body["abstained"] is False
    assert body["citations"][0]["chunk_id"] == str(staff_chunk.id)
    assert body["citations"][0]["filename"] == "q2_notes.txt"
    assert body["latency_ms"] >= 0

    detail = await client.get(f"/api/v1/chat/sessions/{session_id}", headers=staff_headers)
    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert [item["sender_role"] for item in messages] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]

    exported = await client.get(
        f"/api/v1/chat/sessions/{session_id}/export",
        headers=staff_headers,
    )
    assert exported.status_code == 200
    workbook = load_workbook(filename=io_bytes(exported.content))
    assert workbook.sheetnames == ["Executive Brief", "Citations Audit"]
    audit = workbook["Citations Audit"]
    filenames = [row[1] for row in audit.iter_rows(min_row=2, values_only=True)]
    assert "q2_notes.txt" in filenames
    assert "east_warehouse.txt" not in filenames

    removed = await client.delete(f"/api/v1/chat/sessions/{session_id}", headers=staff_headers)
    assert removed.status_code == 204
    missing = await client.get(f"/api/v1/chat/sessions/{session_id}", headers=staff_headers)
    assert missing.status_code == 404


def io_bytes(payload: bytes):
    import io

    return io.BytesIO(payload)
