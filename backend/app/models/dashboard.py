from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KpiMetric(Base):
    __tablename__ = "dashboard_kpis"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(128))
    display: Mapped[str] = mapped_column(String(64))
    delta: Mapped[str | None] = mapped_column(String(32), nullable=True)
    delta_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    sentiment: Mapped[str] = mapped_column(String(16), default="neutral")
    source: Mapped[str] = mapped_column(String(255))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class RegionalRevenueRow(Base):
    __tablename__ = "regional_revenue"

    region: Mapped[str] = mapped_column(String(64), primary_key=True)
    q1_restated: Mapped[float] = mapped_column(Float)
    q2_final: Mapped[float] = mapped_column(Float)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class ComplaintCauseRow(Base):
    __tablename__ = "complaint_causes"

    cause: Mapped[str] = mapped_column(String(64), primary_key=True)
    q1: Mapped[int] = mapped_column(Integer)
    q2: Mapped[int] = mapped_column(Integer)
    highlight: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class DataTrustNote(Base):
    """Single-row table (id = 1) describing excluded drafts / restatements."""

    __tablename__ = "data_trust_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    excluded_draft_label: Mapped[str] = mapped_column(String(64))
    excluded_draft_value_cr: Mapped[float] = mapped_column(Float)
    q1_unadjusted_total_cr: Mapped[float] = mapped_column(Float)
    note: Mapped[str] = mapped_column(Text)


class DashboardMeta(Base):
    """Single-row record (id = 1) of the last document rebuild."""

    __tablename__ = "dashboard_meta"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    refreshed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    status: Mapped[str] = mapped_column(String(16), default="partial")
    detail: Mapped[str] = mapped_column(Text, default="", server_default="")
