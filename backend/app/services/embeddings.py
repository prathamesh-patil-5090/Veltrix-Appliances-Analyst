from __future__ import annotations

import hashlib
import logging
import math
import re
import struct

from openai import AsyncOpenAI

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_DIM = 2048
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


async def embed_texts(
    texts: list[str],
    *,
    settings: Settings | None = None,
) -> list[list[float]]:
    if not texts:
        return []
    cfg = settings or get_settings()
    dims = cfg.embedding_dim or DEFAULT_EMBEDDING_DIM

    if not cfg.openrouter_api_key:
        logger.warning(
            "OPENROUTER_API_KEY missing — using deterministic %d-dim embeddings",
            dims,
        )
        return [_deterministic_embedding(t, dims=dims) for t in texts]

    client = AsyncOpenAI(
        api_key=cfg.openrouter_api_key,
        base_url=cfg.openrouter_base_url,
    )
    out: list[list[float]] = []  # Batch to avoid oversized requests
    batch_size = 32
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        try:
            response = await client.embeddings.create(
                model=cfg.embedding_model,
                input=batch,
            )
            ordered = sorted(response.data, key=lambda d: d.index)
            out.extend([_normalize_vector(list(item.embedding), dims) for item in ordered])
        except Exception:
            logger.exception("OpenRouter embeddings failed; falling back for batch %s", i)
            out.extend([_deterministic_embedding(t, dims=dims) for t in batch])
    return out
