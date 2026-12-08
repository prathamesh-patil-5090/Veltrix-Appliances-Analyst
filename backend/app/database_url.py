"""Normalize common Postgres URLs for SQLAlchemy async + asyncpg."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


def normalize_database_url(url: str) -> str:
    """Accept Neon/libpq-style URLs and make them asyncpg-ready.

    - ``postgresql://`` / ``postgres://`` → ``postgresql+asyncpg://``
    - ``sslmode=require`` → ``ssl=require`` (asyncpg)
    - drops ``channel_binding`` (libpq-only)
    """
    raw = (url or "").strip()
    if not raw:
        return raw

    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://") :]
    if raw.startswith("postgresql://"):
        raw = "postgresql+asyncpg://" + raw[len("postgresql://") :]

    parsed = urlparse(raw)
    if not parsed.scheme.startswith("postgresql"):
        return raw

    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if "sslmode" in query and "ssl" not in query:
        query["ssl"] = query.pop("sslmode")
    else:
        query.pop("sslmode", None)
    query.pop("channel_binding", None)

    return urlunparse(parsed._replace(query=urlencode(query)))
