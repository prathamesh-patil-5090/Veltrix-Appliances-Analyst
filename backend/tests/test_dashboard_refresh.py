from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dashboard import ComplaintCauseRow, DashboardMeta, KpiMetric
from app.models.document import Document, DocumentChunk
from app.models.enums import DocAccessLevel, DocStatus
from app.models.user import User
from app.services.dashboard_refresh import refresh_dashboard
from app.services.parsing import parse_document

DATA = Path(__file__).resolve().parents[2] / "docs" / "data"


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/login/json",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _index(
    db: AsyncSession,
    filename: str,
    *,
    status: DocStatus,
    when: datetime | None = None,
) -> Document:
    path = DATA / filename
    blocks = parse_document(filename, path.read_bytes())
    stamp = when or datetime.now(UTC)
    doc = Document(
        filename=filename,
        s3_key=f"tests/{filename}-{status}",
        content_type="application/octet-stream",
        file_size_bytes=path.stat().st_size,
        access_level=DocAccessLevel.STAFF,
        doc_status=status,
        content_sha256=f"{filename}-{status}"[:64].ljust(64, "0"),
        chunk_count=len(blocks),
        created_at=stamp,
        updated_at=stamp,
    )
    db.add(doc)
    await db.flush()
    for index, block in enumerate(blocks):
        db.add(
            DocumentChunk(
                document_id=doc.id,
                chunk_index=index,
                content=block.text,
                section_label=block.section_label,
                is_table=block.is_table,
            )
        )
    await db.commit()
    return doc


async def _index_reviews(db: AsyncSession, *, include_service: bool = True) -> None:
    await _index(db, "q2_business_review.docx", status=DocStatus.FINAL)
    await _index(db, "q1_business_review.pdf", status=DocStatus.FINAL)
    await _index(db, "q2_review_v09.docx", status=DocStatus.DRAFT)
    if include_service:
        await _index(db, "service_operations_q2.pdf", status=DocStatus.FINAL)


@pytest.mark.asyncio
async def test_refresh_builds_current_corpus_figures(db_session: AsyncSession) -> None:
    await _index_reviews(db_session)

    meta = await refresh_dashboard(db_session)

    assert meta.status == "ok"
    assert meta.detail == ""
    kpis = {
        row.key: row
        for row in (await db_session.execute(select(KpiMetric))).scalars().all()
    }
    assert kpis["net_revenue"].display == "Rs 126.0 Cr"
    assert kpis["net_revenue"].delta == "+10.5%"
    assert kpis["net_revenue"].source == "q2_business_review.docx"
    assert "129.5" not in kpis["net_revenue"].display
    assert kpis["gross_margin"].display == "29.0%"
    assert kpis["units_sold"].display == "104,000"
    assert kpis["service_complaints"].display == "2,210"
    assert kpis["service_complaints"].delta == "+20.1%"
    assert kpis["service_complaints"].sentiment == "negative"
    assert kpis["service_complaints"].source == "service_operations_q2.pdf"

    causes = (await db_session.execute(select(ComplaintCauseRow))).scalars().all()
    compressor = next(row for row in causes if row.cause == "Compressor")
    assert compressor.q1 == 390
    assert compressor.q2 == 760
    assert compressor.highlight is True
    assert sum(row.highlight for row in causes) == 1

    from app.models.dashboard import DataTrustNote, RegionalRevenueRow

    regions = {
        row.region: row
        for row in (await db_session.execute(select(RegionalRevenueRow))).scalars().all()
    }
    assert regions["South"].q1_restated == 36.5
    assert regions["South"].q2_final == 44.0
    assert regions["East"].q2_final == 11.0
    trust = await db_session.get(DataTrustNote, 1)
    assert trust is not None
    assert trust.excluded_draft_value_cr == 129.5
    assert trust.excluded_draft_label == "DRAFT v0.9"
    assert trust.q1_unadjusted_total_cr == 120.0
    assert "129.5" in trust.note


@pytest.mark.asyncio
async def test_refresh_replaces_figures_when_final_review_changes(
    db_session: AsyncSession,
) -> None:
    await _index_reviews(db_session)
    await refresh_dashboard(db_session)

    chunk = (
        await db_session.execute(
            select(DocumentChunk)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                Document.filename == "q2_business_review.docx",
                DocumentChunk.is_table.is_(True),
                DocumentChunk.content.contains("Total | 126.0"),
            )
        )
    ).scalar_one()
    chunk.content = chunk.content.replace("South | 44.0", "South | 48.0").replace(
        "Total | 126.0", "Total | 130.0"
    )
    doc = await db_session.get(Document, chunk.document_id)
    assert doc is not None
    doc.updated_at = datetime.now(UTC) + timedelta(minutes=5)
    await db_session.commit()

    await refresh_dashboard(db_session)

    revenue = await db_session.get(KpiMetric, "net_revenue")
    assert revenue is not None
    assert revenue.display == "Rs 130.0 Cr"
    assert revenue.delta == "+14.0%"


@pytest.mark.asyncio
async def test_refresh_keeps_complaints_when_service_doc_is_missing(
    db_session: AsyncSession, dashboard_data: None
) -> None:
    await _index_reviews(db_session, include_service=False)

    meta = await refresh_dashboard(db_session)

    assert meta.status == "partial"
    assert "service complaint" in meta.detail
    causes = (await db_session.execute(select(ComplaintCauseRow))).scalars().all()
    compressor = next(row for row in causes if row.cause == "Compressor")
    assert (compressor.q1, compressor.q2, compressor.highlight) == (390, 760, True)
    stored = await db_session.get(DashboardMeta, 1)
    assert stored is not None
    assert stored.status == "partial"


@pytest.mark.asyncio
async def test_refresh_endpoint_is_leadership_only(
    client: AsyncClient,
    db_session: AsyncSession,
    staff_user: User,
    admin_user: User,
) -> None:
    await _index_reviews(db_session)
    staff = await _login(client, "staff@veltrix.example", "staffpass123")
    denied = await client.post("/api/v1/dashboard/refresh", headers=staff)
    assert denied.status_code == 403

    admin = await _login(client, "admin@veltrix.example", "adminpass123")
    rebuilt = await client.post("/api/v1/dashboard/refresh", headers=admin)
    assert rebuilt.status_code == 200, rebuilt.text
    body = rebuilt.json()
    assert body["kpis"][0]["display"] == "Rs 126.0 Cr"
    assert body["refresh_status"] == "ok"
    assert body["data_trust"]["excluded_draft_value_cr"] == 129.5
    assert body["refreshed_at"]
