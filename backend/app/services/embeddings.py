from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import random
import re
import struct
from dataclasses import dataclass

from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_DIM = 2048
FALLBACK_MODEL = "fallback:feature-hash"
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _deterministic_embedding(
    text: str,
    dims: int = DEFAULT_EMBEDDING_DIM,
) -> list[float]:
    """
    Offline/test fallback matching nvidia/nemotron-3.5-embed-1b:free's output shape:
    2048-dim unit-normalized vector (L2 norm == 1.0).

    Uses signed feature hashing over word tokens + 3-char subword n-grams so
    lexically similar texts produce high positive cosine similarity (unlike
    hashing the whole string, which produces ~0 similarity on any edit).
    """
    vec = [0.0] * dims
    tokens = _TOKEN_RE.findall(text.lower())

    features: list[tuple[str, float]] = []
    for tok in tokens:
        features.append((f"w:{tok}", 1.0))
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                features.append((f"g:{tok[i : i + 3]}", 0.35))

    if not features:
        features.append((f"raw:{text}", 1.0))

    # Project each feature into 4 signed buckets for smooth Gaussian-like coords
    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=16).digest()
        for slot in range(4):
            raw_u32 = struct.unpack_from("<I", digest, slot * 4)[0]
            idx = (raw_u32 >> 1) % dims
            sign = 1.0 if (raw_u32 & 1) else -1.0
            vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _normalize_vector(vec: list[float], dims: int) -> list[float]:
    """Ensure exact dimension and unit L2 norm for pgvector(dims)."""
    if len(vec) > dims:
        vec = vec[:dims]
    elif len(vec) < dims:
        vec = vec + [0.0] * (dims - len(vec))
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


@dataclass
class EmbeddingResult:
    vectors: list[list[float]]
    model: str


def _fallback_batch(texts: list[str], dims: int) -> list[list[float]]:
    return [_deterministic_embedding(t, dims=dims) for t in texts]


async def _embed_batch_with_retry(client: AsyncOpenAI, model: str, batch: list[str]):
    delay = 0.5
    for attempt in range(3):
        try:
            return await client.embeddings.create(model=model, input=batch)
        except APIStatusError as exc:
            if exc.status_code not in _RETRYABLE_STATUS or attempt == 2:
                raise
        except (APITimeoutError, APIConnectionError):
            if attempt == 2:
                raise
        await asyncio.sleep(delay + random.random() * 0.25)
        delay *= 2
    raise RuntimeError("embedding retries exhausted")


async def embed_texts(
    texts: list[str],
    *,
    settings: Settings | None = None,
) -> EmbeddingResult:
    if not texts:
        return EmbeddingResult(vectors=[], model=FALLBACK_MODEL)
    cfg = settings or get_settings()
    dims = cfg.embedding_dim or DEFAULT_EMBEDDING_DIM

    if not cfg.openrouter_api_key:
        logger.warning(
            "OPENROUTER_API_KEY missing — using deterministic %d-dim embeddings",
            dims,
        )
        return EmbeddingResult(
            vectors=_fallback_batch(texts, dims),
            model=FALLBACK_MODEL,
        )

    client = AsyncOpenAI(
        api_key=cfg.openrouter_api_key,
        base_url=cfg.openrouter_base_url,
        timeout=30.0,
    )
    out: list[list[float]] = []
    used_fallback = False
    batch_size = 32
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        try:
            response = await _embed_batch_with_retry(client, cfg.embedding_model, batch)
            ordered = sorted(response.data, key=lambda d: d.index)
            out.extend([_normalize_vector(list(item.embedding), dims) for item in ordered])
        except Exception:
            logger.exception("OpenRouter embeddings failed; falling back for batch %s", i)
            used_fallback = True
            out.extend(_fallback_batch(batch, dims))
    model = FALLBACK_MODEL if used_fallback else cfg.embedding_model
    return EmbeddingResult(vectors=out, model=model)
