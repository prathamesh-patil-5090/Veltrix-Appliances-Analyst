"""Rebuild dashboard rows from indexed document chunks.

Figures are parsed from table text. The analyst model is not called.
A section that cannot be parsed is left as it was, and the rebuild is marked partial.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dashboard import (
    ComplaintCauseRow,
    DashboardMeta,
    DataTrustNote,
    KpiMetric,
    RegionalRevenueRow,
)
from app.models.document import Document, DocumentChunk
from app.services.analyst_agent import format_calculation

REGIONS = ("North", "South", "West", "East")
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
_SAME_BASIS = re.compile(
    r"North\s+([\d,.]+)\s*,\s*South\s+([\d,.]+)\s*,\s*West\s+([\d,.]+)\s*,\s*East\s+([\d,.]+)",
    re.IGNORECASE,
)
_DRAFT_LABEL = re.compile(r"DRAFT\s+v[\d.]+", re.IGNORECASE)


@dataclass(frozen=True)
class SourceChunk:
    filename: str
    doc_status: str
    content: str
    is_table: bool
    updated_at: datetime
    document_key: str


@dataclass
class ParsedDashboard:
    regions: dict[str, tuple[float, float]] | None = None
    q2_total: float | None = None
    revenue_source: str | None = None
    gross_margin: str | None = None
    units_sold: int | None = None
    measure_source: str | None = None
    causes: list[tuple[str, int, int]] | None = None
    complaint_q1: int | None = None
    complaint_q2: int | None = None
    complaint_source: str | None = None
    draft_label: str | None = None
    draft_total: float | None = None
    q1_unadjusted: float | None = None
    missing: list[str] = field(default_factory=list)


def _number(raw: str) -> float | None:
    match = _NUMBER.search(raw.replace(" ", ""))
    if match is None:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def _table_rows(content: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in content.splitlines():
        if "|" not in line:
            continue
        cells = [cell.strip() for cell in line.split("|")]
        if any(cells):
            rows.append(cells)
    return rows


def _signed_percent(new: float, old: float) -> tuple[str, str] | None:
    """Return (display, sentiment) using half-up percentage rounding."""
    if old == 0:
        return None
    shown = format_calculation(f"(({new} - {old}) / {old}) * 100")
    value = Decimal(shown)
    if value > 0:
        sentiment = "positive"
        display = f"+{shown}%"
    elif value < 0:
        sentiment = "negative"
        display = f"{shown}%"
    else:
        sentiment = "neutral"
        display = f"{shown}%"
    return display, sentiment


def _q2_revenue_table(chunk: SourceChunk) -> tuple[dict[str, float], float] | None:
    if not chunk.is_table or chunk.doc_status != "final":
        return None
    rows = _table_rows(chunk.content)
    if len(rows) < 2 or len(rows[0]) != 2:
        return None
    header = [cell.lower() for cell in rows[0]]
    if header[0] != "region" or "q2" not in header[1] or "q1" in header[1]:
        return None
    found: dict[str, float] = {}
    total: float | None = None
    for cells in rows[1:]:
        if len(cells) < 2:
            continue
        label = cells[0].strip().lower()
        value = _number(cells[1])
        if value is None:
            continue
        if label == "total":
            total = value
            continue
        for region in REGIONS:
            if label == region.lower():
                found[region] = value
    if len(found) != 4:
        return None
    if total is None:
        total = round(sum(found.values()), 1)
    return found, total


def _q1_revenue_total(chunk: SourceChunk) -> float | None:
    if not chunk.is_table or chunk.doc_status != "final":
        return None
    rows = _table_rows(chunk.content)
    if len(rows) < 2 or len(rows[0]) != 2:
        return None
    header = [cell.lower() for cell in rows[0]]
    if header[0] != "region" or "q1" not in header[1] or "q2" in header[1]:
        return None
    for cells in rows[1:]:
        if len(cells) >= 2 and cells[0].strip().lower() == "total":
            return _number(cells[1])
    return None


def _draft_revenue_total(chunk: SourceChunk) -> float | None:
    if not chunk.is_table or chunk.doc_status != "draft":
        return None
    parsed = _q2_revenue_table(SourceChunk(
        filename=chunk.filename,
        doc_status="final",
        content=chunk.content,
        is_table=True,
        updated_at=chunk.updated_at,
        document_key=chunk.document_key,
    ))
    if parsed is None:
        return None
    return parsed[1]


def _measures(chunk: SourceChunk) -> tuple[str | None, int | None]:
    if not chunk.is_table or chunk.doc_status != "final":
        return None, None
    rows = _table_rows(chunk.content)
    if len(rows) < 2 or len(rows[0]) != 2:
        return None, None
    header = [cell.lower() for cell in rows[0]]
    if header[0] != "measure" or "q2" not in header[1]:
        return None, None
    margin: str | None = None
    units: int | None = None
    for cells in rows[1:]:
        if len(cells) < 2:
            continue
        label = cells[0].strip().lower()
        if label == "gross margin" and "%" in cells[1]:
            margin = cells[1].strip()
        elif label == "units sold":
            value = _number(cells[1])
            if value is not None:
                units = int(value)
    return margin, units


def _causes(chunk: SourceChunk) -> tuple[list[tuple[str, int, int]], int, int] | None:
    if not chunk.is_table or chunk.doc_status != "final":
        return None
    rows = _table_rows(chunk.content)
    if len(rows) < 2 or len(rows[0]) < 3:
        return None
    header = [cell.lower() for cell in rows[0]]
    if header[0] != "cause" or "q1" not in header[1] or "q2" not in header[2]:
        return None
    causes: list[tuple[str, int, int]] = []
    q1_total: int | None = None
    q2_total: int | None = None
    for cells in rows[1:]:
        if len(cells) < 3:
            continue
        label = cells[0].strip()
        q1 = _number(cells[1])
        q2 = _number(cells[2])
        if q1 is None or q2 is None:
            continue
        if label.lower() == "total":
            q1_total = int(q1)
            q2_total = int(q2)
            continue
        causes.append((label, int(q1), int(q2)))
    if not causes:
        return None
    if q1_total is None:
        q1_total = sum(item[1] for item in causes)
    if q2_total is None:
        q2_total = sum(item[2] for item in causes)
    return causes, q1_total, q2_total


def _same_basis(text: str) -> dict[str, float] | None:
    if "same basis" not in text.lower():
        return None
    match = _SAME_BASIS.search(text)
    if match is None:
        return None
    values = [_number(group) for group in match.groups()]
    if any(value is None for value in values):
        return None
    return {region: float(value) for region, value in zip(REGIONS, values, strict=True)}


def parse_dashboard_chunks(chunks: list[SourceChunk]) -> ParsedDashboard:
    parsed = ParsedDashboard()
    by_doc: dict[str, list[SourceChunk]] = {}
    for chunk in chunks:
        by_doc.setdefault(chunk.document_key, []).append(chunk)

    q2_candidates: list[tuple[datetime, str, dict[str, float], float]] = []
    q1_candidates: list[tuple[datetime, str, float]] = []
    draft_candidates: list[tuple[datetime, str, float, str]] = []
    measure_candidates: list[tuple[datetime, str, str | None, int | None]] = []
    cause_candidates: list[tuple[datetime, str, tuple[list[tuple[str, int, int]], int, int]]] = []
    basis_by_doc: dict[str, dict[str, float]] = {}

    for key, group in by_doc.items():
        status = group[0].doc_status
        filename = group[0].filename
        updated = max(item.updated_at for item in group)
        combined = "\n".join(item.content for item in group)
        if status == "final":
            basis = _same_basis(combined)
            if basis is not None:
                basis_by_doc[key] = basis
        if status == "draft":
            label_match = _DRAFT_LABEL.search(combined)
            label = label_match.group(0) if label_match else "DRAFT"
            for chunk in group:
                total = _draft_revenue_total(chunk)
                if total is not None:
                    draft_candidates.append((updated, filename, total, label))
        for chunk in group:
            revenue = _q2_revenue_table(chunk)
            if revenue is not None:
                regions, total = revenue
                q2_candidates.append((updated, key, regions, total))
            q1_total = _q1_revenue_total(chunk)
            if q1_total is not None:
                q1_candidates.append((updated, filename, q1_total))
            margin, units = _measures(chunk)
            if margin is not None or units is not None:
                measure_candidates.append((updated, filename, margin, units))
            causes = _causes(chunk)
            if causes is not None:
                cause_candidates.append((updated, filename, causes))

    if q2_candidates:
        q2_candidates.sort(key=lambda item: item[0], reverse=True)
        _, key, q2_regions, q2_total = q2_candidates[0]
        basis = basis_by_doc.get(key)
        if basis is None and basis_by_doc:
            latest_key = max(
                basis_by_doc,
                key=lambda item: max(chunk.updated_at for chunk in by_doc[item]),
            )
            basis = basis_by_doc[latest_key]
        if basis is not None:
            parsed.regions = {region: (basis[region], q2_regions[region]) for region in REGIONS}
            parsed.q2_total = q2_total
            parsed.revenue_source = next(
                chunk.filename for chunk in by_doc[key]
            )
        else:
            parsed.missing.append("restated Q1 regional figures not found")
    else:
        parsed.missing.append("Q2 regional revenue table not found")

    if measure_candidates:
        measure_candidates.sort(key=lambda item: item[0], reverse=True)
        _, filename, margin, units = measure_candidates[0]
        parsed.gross_margin = margin
        parsed.units_sold = units
        parsed.measure_source = filename
    if parsed.gross_margin is None:
        parsed.missing.append("gross margin not found")
    if parsed.units_sold is None:
        parsed.missing.append("units sold not found")

    if cause_candidates:
        service = [item for item in cause_candidates if "service" in item[1].lower()]
        chosen = max(service or cause_candidates, key=lambda item: item[0])
        _, filename, (causes, q1_total, q2_total) = chosen
        parsed.causes = causes
        parsed.complaint_q1 = q1_total
        parsed.complaint_q2 = q2_total
        parsed.complaint_source = filename
    else:
        parsed.missing.append("service complaint causes not found")

    if draft_candidates:
        _, _, total, label = max(draft_candidates, key=lambda item: item[0])
        parsed.draft_label = label
        parsed.draft_total = total
    else:
        parsed.missing.append("draft Q2 total not found")

    if q1_candidates:
        preferred = [item for item in q1_candidates if "q1" in item[1].lower()]
        _, _, total = max(preferred or q1_candidates, key=lambda item: item[0])
        parsed.q1_unadjusted = total
    else:
        parsed.missing.append("unadjusted Q1 total not found")

    return parsed


async def _upsert_kpi(db: AsyncSession, **fields: object) -> None:
    key = str(fields["key"])
    row = await db.get(KpiMetric, key)
    if row is None:
        db.add(KpiMetric(**fields))  # type: ignore[arg-type]
        return
    for name, value in fields.items():
        setattr(row, name, value)


async def _replace_regions(
    db: AsyncSession, regions: dict[str, tuple[float, float]]
) -> None:
    existing = (await db.execute(select(RegionalRevenueRow))).scalars().all()
    by_name = {row.region: row for row in existing}
    for index, region in enumerate(REGIONS, start=1):
        q1, q2 = regions[region]
        row = by_name.get(region)
        if row is None:
            db.add(RegionalRevenueRow(region=region, q1_restated=q1, q2_final=q2, sort_order=index))
        else:
            row.q1_restated = q1
            row.q2_final = q2
            row.sort_order = index
    for region, row in by_name.items():
        if region not in regions:
            await db.delete(row)


async def _replace_causes(db: AsyncSession, causes: list[tuple[str, int, int]]) -> None:
    increases = [q2 - q1 for _, q1, q2 in causes]
    peak = max(increases) if increases else 0
    highlighted = False
    existing = (await db.execute(select(ComplaintCauseRow))).scalars().all()
    by_name = {row.cause: row for row in existing}
    keep: set[str] = set()
    for index, (cause, q1, q2) in enumerate(causes, start=1):
        highlight = peak > 0 and (q2 - q1) == peak and not highlighted
        if highlight:
            highlighted = True
        keep.add(cause)
        row = by_name.get(cause)
        if row is None:
            db.add(ComplaintCauseRow(cause=cause, q1=q1, q2=q2, highlight=highlight, sort_order=index))
        else:
            row.q1 = q1
            row.q2 = q2
            row.highlight = highlight
            row.sort_order = index
    for cause, row in by_name.items():
        if cause not in keep:
            await db.delete(row)


def _trust_note(label: str, value: float) -> str:
    return (
        f"{label} (Rs {value:.1f} Cr) is excluded from these figures. "
        "Q1 numbers are restated for distributor incentive deductions."
    )


async def _apply(db: AsyncSession, parsed: ParsedDashboard) -> None:
    if parsed.regions is not None and parsed.q2_total is not None and parsed.revenue_source:
        await _replace_regions(db, parsed.regions)
        q1_total = sum(q1 for q1, _ in parsed.regions.values())
        growth = _signed_percent(parsed.q2_total, q1_total)
        delta, sentiment = growth if growth else (None, "neutral")
        await _upsert_kpi(
            db,
            key="net_revenue",
            label="Q2 Net Revenue",
            display=f"Rs {parsed.q2_total:.1f} Cr",
            delta=delta,
            delta_label="like-for-like vs restated Q1" if delta else None,
            sentiment=sentiment if delta else "neutral",
            source=parsed.revenue_source,
            sort_order=1,
        )

    if parsed.gross_margin and parsed.measure_source:
        await _upsert_kpi(
            db,
            key="gross_margin",
            label="Gross Margin",
            display=parsed.gross_margin,
            delta=None,
            delta_label=None,
            sentiment="neutral",
            source=parsed.measure_source,
            sort_order=2,
        )
    if parsed.units_sold is not None and parsed.measure_source:
        await _upsert_kpi(
            db,
            key="units_sold",
            label="Units Sold",
            display=f"{parsed.units_sold:,}",
            delta=None,
            delta_label=None,
            sentiment="neutral",
            source=parsed.measure_source,
            sort_order=3,
        )

    if (
        parsed.causes is not None
        and parsed.complaint_q1 is not None
        and parsed.complaint_q2 is not None
        and parsed.complaint_source
    ):
        await _replace_causes(db, parsed.causes)
        growth = _signed_percent(parsed.complaint_q2, parsed.complaint_q1)
        if growth is None:
            delta, sentiment = None, "neutral"
        else:
            delta, raw = growth
            sentiment = "negative" if raw == "positive" else "positive" if raw == "negative" else "neutral"
        await _upsert_kpi(
            db,
            key="service_complaints",
            label="Service Complaints",
            display=f"{parsed.complaint_q2:,}",
            delta=delta,
            delta_label="QoQ" if delta else None,
            sentiment=sentiment,
            source=parsed.complaint_source,
            sort_order=4,
        )

    trust = await db.get(DataTrustNote, 1)
    draft_label = parsed.draft_label or (trust.excluded_draft_label if trust else None)
    draft_total = parsed.draft_total if parsed.draft_total is not None else (
        trust.excluded_draft_value_cr if trust else None
    )
    unadjusted = parsed.q1_unadjusted if parsed.q1_unadjusted is not None else (
        trust.q1_unadjusted_total_cr if trust else None
    )
    if draft_label and draft_total is not None and unadjusted is not None:
        note = _trust_note(draft_label, draft_total) if parsed.draft_total is not None else (
            trust.note if trust else _trust_note(draft_label, draft_total)
        )
        if trust is None:
            db.add(
                DataTrustNote(
                    id=1,
                    excluded_draft_label=draft_label,
                    excluded_draft_value_cr=draft_total,
                    q1_unadjusted_total_cr=unadjusted,
                    note=note,
                )
            )
        else:
            trust.excluded_draft_label = draft_label
            trust.excluded_draft_value_cr = draft_total
            trust.q1_unadjusted_total_cr = unadjusted
            trust.note = note

    status = "ok" if not parsed.missing else "partial"
    detail = "; ".join(parsed.missing)
    meta = await db.get(DashboardMeta, 1)
    now = datetime.now(UTC)
    if meta is None:
        db.add(DashboardMeta(id=1, refreshed_at=now, status=status, detail=detail))
    else:
        meta.refreshed_at = now
        meta.status = status
        meta.detail = detail


async def refresh_dashboard(db: AsyncSession) -> DashboardMeta:
    """Read indexed chunks and upsert dashboard tables. Commits the session."""
    rows = (
        await db.execute(
            select(DocumentChunk, Document).join(Document, Document.id == DocumentChunk.document_id)
        )
    ).all()
    chunks = [
        SourceChunk(
            filename=doc.filename,
            doc_status=str(doc.doc_status),
            content=chunk.content,
            is_table=bool(chunk.is_table),
            updated_at=doc.updated_at or datetime.now(UTC),
            document_key=str(doc.id),
        )
        for chunk, doc in rows
    ]
    parsed = parse_dashboard_chunks(chunks)
    await _apply(db, parsed)
    await db.commit()
    meta = await db.get(DashboardMeta, 1)
    if meta is None:
        raise RuntimeError("dashboard rebuild did not record metadata")
    return meta
