"""dashboard tables and seed data

Revision ID: 20260326_0002
Revises: 20260326_0001
Create Date: 2026-03-26 00:10:00

Seeds the Q2 business review figures directly into Postgres.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260326_0002"
down_revision: Union[str, Sequence[str], None] = "20260326_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

REVIEW = "q2_business_review.docx"
SERVICE = "service_operations_q2.pdf"


def upgrade() -> None:
    kpis = op.create_table(
        "dashboard_kpis",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("display", sa.String(length=64), nullable=False),
        sa.Column("delta", sa.String(length=32), nullable=True),
        sa.Column("delta_label", sa.String(length=128), nullable=True),
        sa.Column("sentiment", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=255), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )
    regions = op.create_table(
        "regional_revenue",
        sa.Column("region", sa.String(length=64), nullable=False),
        sa.Column("q1_restated", sa.Float(), nullable=False),
        sa.Column("q2_final", sa.Float(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("region"),
    )
    causes = op.create_table(
        "complaint_causes",
        sa.Column("cause", sa.String(length=64), nullable=False),
        sa.Column("q1", sa.Integer(), nullable=False),
        sa.Column("q2", sa.Integer(), nullable=False),
        sa.Column("highlight", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("cause"),
    )
    trust = op.create_table(
        "data_trust_notes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("excluded_draft_label", sa.String(length=64), nullable=False),
        sa.Column("excluded_draft_value_cr", sa.Float(), nullable=False),
        sa.Column("q1_unadjusted_total_cr", sa.Float(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.bulk_insert(
        kpis,
        [
            {
                "key": "net_revenue",
                "label": "Q2 Net Revenue",
                "display": "Rs 126.0 Cr",
                "delta": "+10.5%",
                "delta_label": "like-for-like vs restated Q1",
                "sentiment": "positive",
                "source": REVIEW,
                "sort_order": 1,
            },
            {
                "key": "gross_margin",
                "label": "Gross Margin",
                "display": "29.0%",
                "delta": None,
                "delta_label": None,
                "sentiment": "neutral",
                "source": REVIEW,
                "sort_order": 2,
            },
            {
                "key": "units_sold",
                "label": "Units Sold",
                "display": "104,000",
                "delta": None,
                "delta_label": None,
                "sentiment": "neutral",
                "source": REVIEW,
                "sort_order": 3,
            },
            {
                "key": "service_complaints",
                "label": "Service Complaints",
                "display": "2,210",
                "delta": "+20.1%",
                "delta_label": "QoQ",
                "sentiment": "negative",
                "source": SERVICE,
                "sort_order": 4,
            },
        ],
    )
    op.bulk_insert(
        regions,
        [
            {"region": "North", "q1_restated": 39.0, "q2_final": 40.0, "sort_order": 1},
            {"region": "South", "q1_restated": 36.5, "q2_final": 44.0, "sort_order": 2},
            {"region": "West", "q1_restated": 27.0, "q2_final": 31.0, "sort_order": 3},
            {"region": "East", "q1_restated": 11.5, "q2_final": 11.0, "sort_order": 4},
        ],
    )
    op.bulk_insert(
        causes,
        [
            {"cause": "Compressor", "q1": 390, "q2": 760, "highlight": True, "sort_order": 1},
            {"cause": "Installation", "q1": 680, "q2": 690, "highlight": False, "sort_order": 2},
            {"cause": "Delivery Damage", "q1": 430, "q2": 420, "highlight": False, "sort_order": 3},
            {"cause": "Other", "q1": 340, "q2": 340, "highlight": False, "sort_order": 4},
        ],
    )
    op.bulk_insert(
        trust,
        [
            {
                "id": 1,
                "excluded_draft_label": "DRAFT v0.9",
                "excluded_draft_value_cr": 129.5,
                "q1_unadjusted_total_cr": 120.0,
                "note": (
                    "DRAFT v0.9 (Rs 129.5 Cr) is excluded from these figures. "
                    "Q1 numbers are restated for distributor incentive deductions."
                ),
            }
        ],
    )


def downgrade() -> None:
    op.drop_table("data_trust_notes")
    op.drop_table("complaint_causes")
    op.drop_table("regional_revenue")
    op.drop_table("dashboard_kpis")
