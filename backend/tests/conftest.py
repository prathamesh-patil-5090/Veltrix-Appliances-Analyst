from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.auth.passwords import hash_password
from app.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.security import limiter
from app.models.dashboard import (
    ComplaintCauseRow,
    DataTrustNote,
    KpiMetric,
    RegionalRevenueRow,
)
from app.models.enums import UserRole
from app.models.user import User

# Shared in-memory DB across connections (StaticPool)
TEST_DATABASE_URL = "sqlite+aiosqlite://"


@pytest.fixture(autouse=True)
def _test_settings(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-jwt-auth-min-32-bytes!!",
    )
    monkeypatch.setenv("REFRESH_COOKIE_SECURE", "false")
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    # Shared in-memory limiter; keep auth tests from colliding across the suite.
    get_settings.cache_clear()
    # Limits are bound at import time; clear shared in-memory counters each test.
    limiter.reset()
    yield
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine):
    session_factory = async_sessionmaker(
        db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_engine):
    session_factory = async_sessionmaker(
        db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_user(db_session: AsyncSession) -> User:
    user = User(
        email="admin@veltrix.example",
        full_name="Admin User",
        password_hash=hash_password("adminpass123"),
        default_role=UserRole.LEADERSHIP,
        is_active=True,
        is_superuser=True,
        token_version=1,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def dashboard_data(db_session: AsyncSession) -> None:
    """Mirror of the rows the Alembic migration seeds into Postgres."""
    db_session.add_all(
        [
            KpiMetric(key="net_revenue", label="Q2 Net Revenue", display="Rs 126.0 Cr",
                      delta="+10.5%", delta_label="like-for-like vs restated Q1",
                      sentiment="positive", source="q2_business_review.docx", sort_order=1),
            KpiMetric(key="gross_margin", label="Gross Margin", display="29.0%",
                      sentiment="neutral", source="q2_business_review.docx", sort_order=2),
            KpiMetric(key="units_sold", label="Units Sold", display="104,000",
                      sentiment="neutral", source="q2_business_review.docx", sort_order=3),
            KpiMetric(key="service_complaints", label="Service Complaints", display="2,210",
                      delta="+20.1%", delta_label="QoQ", sentiment="negative",
                      source="service_operations_q2.pdf", sort_order=4),
            RegionalRevenueRow(region="North", q1_restated=39.0, q2_final=40.0, sort_order=1),
            RegionalRevenueRow(region="South", q1_restated=36.5, q2_final=44.0, sort_order=2),
            RegionalRevenueRow(region="West", q1_restated=27.0, q2_final=31.0, sort_order=3),
            RegionalRevenueRow(region="East", q1_restated=11.5, q2_final=11.0, sort_order=4),
            ComplaintCauseRow(cause="Compressor", q1=390, q2=760, highlight=True, sort_order=1),
            ComplaintCauseRow(cause="Installation", q1=680, q2=690, sort_order=2),
            ComplaintCauseRow(cause="Delivery Damage", q1=430, q2=420, sort_order=3),
            ComplaintCauseRow(cause="Other", q1=340, q2=340, sort_order=4),
            DataTrustNote(id=1, excluded_draft_label="DRAFT v0.9",
                          excluded_draft_value_cr=129.5, q1_unadjusted_total_cr=120.0,
                          note="DRAFT v0.9 is excluded; Q1 restated."),
        ]
    )
    await db_session.commit()


@pytest_asyncio.fixture
async def staff_user(db_session: AsyncSession) -> User:
    user = User(
        email="staff@veltrix.example",
        full_name="Staff User",
        password_hash=hash_password("staffpass123"),
        default_role=UserRole.STAFF,
        is_active=True,
        is_superuser=False,
        token_version=1,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user
