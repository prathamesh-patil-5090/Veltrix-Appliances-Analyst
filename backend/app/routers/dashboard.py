from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select

from app.auth.deps import CurrentUser, DbSession
from app.config import get_settings
from app.models.dashboard import (
    ComplaintCauseRow,
    DataTrustNote,
    KpiMetric,
    RegionalRevenueRow,
)
from app.models.enums import UserRole
from app.schemas.dashboard import (
    ComplaintCause,
    DashboardResponse,
    DataTrust,
    Kpi,
    RegionalRevenue,
)
from app.security import limiter

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardResponse)
@limiter.limit(get_settings().rate_limit_default)
async def get_dashboard(
    request: Request,
    response: Response,
    db: DbSession,
    current_user: CurrentUser,
) -> DashboardResponse:
    """Dashboard data read from Postgres. Role comes from the DB user, not client headers."""
    kpis = (
        (await db.execute(select(KpiMetric).order_by(KpiMetric.sort_order)))
        .scalars()
        .all()
    )
    regions = (
        (
            await db.execute(
                select(RegionalRevenueRow).order_by(RegionalRevenueRow.sort_order)
            )
        )
        .scalars()
        .all()
    )
    causes = (
        (
            await db.execute(
                select(ComplaintCauseRow).order_by(ComplaintCauseRow.sort_order)
            )
        )
        .scalars()
        .all()
    )
    trust = (
        await db.execute(select(DataTrustNote).where(DataTrustNote.id == 1))
    ).scalar_one_or_none()

    if not kpis or not regions or not causes or trust is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dashboard data has not been seeded (run: alembic upgrade head)",
        )

    return DashboardResponse(
        role=UserRole(current_user.default_role),
        kpis=[
            Kpi(
                key=k.key,
                label=k.label,
                display=k.display,
                delta=k.delta,
                delta_label=k.delta_label,
                sentiment=k.sentiment,  # type: ignore[arg-type]
                source=k.source,
            )
            for k in kpis
        ],
        regional_revenue=[
            RegionalRevenue(
                region=r.region,
                q1_restated=r.q1_restated,
                q2_final=r.q2_final,
            )
            for r in regions
        ],
        complaints=[
            ComplaintCause(cause=c.cause, q1=c.q1, q2=c.q2, highlight=c.highlight)
            for c in causes
        ],
        data_trust=DataTrust(
            excluded_draft_label=trust.excluded_draft_label,
            excluded_draft_value_cr=trust.excluded_draft_value_cr,
            q1_unadjusted_total_cr=trust.q1_unadjusted_total_cr,
            q1_restated_total_cr=round(sum(r.q1_restated for r in regions), 1),
            note=trust.note,
        ),
    )
