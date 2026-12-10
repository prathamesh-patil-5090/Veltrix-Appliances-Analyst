from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.models.enums import UserRole


class Kpi(BaseModel):
    key: str
    label: str
    display: str
    delta: str | None = None
    delta_label: str | None = None
    # positive = good for the business, negative = bad (e.g. complaints rising)
    sentiment: Literal["positive", "negative", "neutral"] = "neutral"
    source: str


class RegionalRevenue(BaseModel):
    region: str
    q1_restated: float
    q2_final: float


class ComplaintCause(BaseModel):
    cause: str
    q1: int
    q2: int
    highlight: bool = False


class DataTrust(BaseModel):
    excluded_draft_label: str
    excluded_draft_value_cr: float
    q1_unadjusted_total_cr: float
    q1_restated_total_cr: float
    note: str


class DashboardResponse(BaseModel):
    role: UserRole
    kpis: list[Kpi]
    regional_revenue: list[RegionalRevenue]
    complaints: list[ComplaintCause]
    data_trust: DataTrust
    refreshed_at: datetime | None = None
    refresh_status: str | None = None
    refresh_detail: str | None = None
