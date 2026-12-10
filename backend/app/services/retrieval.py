"""Role-filtered hybrid retrieval over document chunks.

Staff never see leadership chunks. Ranking mixes BM25 with cosine similarity
and fuses the two lists with reciprocal rank fusion.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from uuid import UUID

from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.document import Document, DocumentChunk
from app.models.enums import DocAccessLevel, UserRole
from app.services.embeddings import embed_texts

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_FIXTURE_RE = re.compile(r"(^|[_\-.])test([_\-.]|$)|test fixture", re.IGNORECASE)
_STOP = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "what",
        "which",
        "why",
        "with",
    }
)
RRF_K = 60
CANDIDATE_CAP = 400
VECTOR_MIN_SCORE = 0.16


@dataclass
class RetrievedChunk:
    chunk_id: UUID
    document_id: UUID
    filename: str
    section_label: str
    doc_status: str
    access_level: str
    content: str
    score: float

    @property
    def snippet(self) -> str:
        text = " ".join(self.content.split())
        return text[:360]


def _tokens(text: str) -> list[str]:
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOP]


def _cosine(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0  # Stored vectors are unit-normalized; guard against drift.
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def _rrf(rank_lists: list[list[UUID]]) -> dict[UUID, float]:
    scores: dict[UUID, float] = {}
    for ranked in rank_lists:
        for index, chunk_id in enumerate(ranked):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + index + 1)
    return scores


def _searchable_text(row: DocumentChunk) -> str:
    doc = row.document
    parts = [
        doc.filename if doc else "",
        row.section_label or "",
        str(doc.doc_status) if doc else "",
        row.content,
    ]
    return " ".join(part for part in parts if part)


async def hybrid_search(
    db: AsyncSession,
    query: str,
    role: UserRole | str,
    *,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    """Search only chunks the role is allowed to read."""
    stmt = (
        select(DocumentChunk)
        .join(Document, Document.id == DocumentChunk.document_id)
        .options(selectinload(DocumentChunk.document))
        .order_by(Document.updated_at.desc(), DocumentChunk.chunk_index.asc())
        .limit(CANDIDATE_CAP)
    )
    if UserRole(role) == UserRole.STAFF:
        stmt = stmt.where(Document.access_level == DocAccessLevel.STAFF)

    rows = (await db.execute(stmt)).scalars().all()
    if "test" not in set(_tokens(query)):
        rows = [
            row
            for row in rows
            if not _FIXTURE_RE.search(row.document.filename if row.document else "")
            and not _FIXTURE_RE.search(row.section_label or "")
        ]
    if not rows:
        return []

    query_tokens = _tokens(query)
    query_set = set(query_tokens)
    corpus = [_tokens(_searchable_text(row)) for row in rows]
    bm25_ranked: list[UUID] = []
    if query_tokens and any(corpus):
        # BM25Okapi requires a non-empty token list per document.
        # On a very small corpus IDF can be negative, so overlap — not the
        # sign of the score — decides whether a chunk is a keyword hit.
        safe_corpus = [tokens or ["__empty__"] for tokens in corpus]
        bm25 = BM25Okapi(safe_corpus)
        scores = bm25.get_scores(query_tokens)
        overlapping = [
            index
            for index, tokens in enumerate(corpus)
            if query_set & set(tokens)
        ]
        overlapping.sort(key=lambda index: float(scores[index]), reverse=True)
        bm25_ranked = [rows[index].id for index in overlapping][:40]

    embedded = await embed_texts([query])
    query_vec = embedded.vectors[0] if embedded.vectors else None
    vector_pairs = [
        (row.id, _cosine(query_vec, list(row.embedding) if row.embedding is not None else None))
        for row in rows
    ]
    vector_ranked = [
        chunk_id
        for chunk_id, score in sorted(vector_pairs, key=lambda item: item[1], reverse=True)
        if score >= VECTOR_MIN_SCORE
    ][:40]

    fused = _rrf([bm25_ranked, vector_ranked])
    if not fused:
        return []

    by_id = {row.id: row for row in rows}

    allow_draft = bool(re.search(r"\bdraft\b|v0\.9|superseded", query, re.IGNORECASE))

    def _rank(item: tuple[UUID, float]) -> float:
        chunk_id, score = item
        doc = by_id[chunk_id].document
        status = str(doc.doc_status) if doc else ""
        if allow_draft:
            return score
        return score + (0.004 if status == "final" else 0.0) # Nudge final documents ahead of a draft when the fused scores are close.

    ranked = sorted(fused.items(), key=_rank, reverse=True)
    if not allow_draft:
        finals = [
            item
            for item in ranked
            if str(by_id[item[0]].document.doc_status) == "final"
        ]
        if len(finals) >= min(3, top_k):
            ranked = finals
    ordered = ranked[:top_k]
    found: list[RetrievedChunk] = []
    for chunk_id, score in ordered:
        row = by_id[chunk_id]
        doc = row.document
        found.append(
            RetrievedChunk(
                chunk_id=row.id,
                document_id=doc.id,
                filename=doc.filename,
                section_label=row.section_label or "",
                doc_status=str(doc.doc_status),
                access_level=str(doc.access_level),
                content=row.content,
                score=score,
            )
        )
    return found
