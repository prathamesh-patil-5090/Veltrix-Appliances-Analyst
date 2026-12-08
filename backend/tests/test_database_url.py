from app.database_url import normalize_database_url


def test_normalize_plain_postgresql_and_sslmode() -> None:
    raw = (
        "postgresql://user:pass@ep-example.neon.tech/neondb"
        "?sslmode=require&channel_binding=require"
    )
    out = normalize_database_url(raw)
    assert out.startswith("postgresql+asyncpg://")
    assert "ssl=require" in out
    assert "sslmode" not in out
    assert "channel_binding" not in out


def test_normalize_already_asyncpg() -> None:
    raw = "postgresql+asyncpg://user:pass@localhost/db?ssl=require"
    assert normalize_database_url(raw) == raw
