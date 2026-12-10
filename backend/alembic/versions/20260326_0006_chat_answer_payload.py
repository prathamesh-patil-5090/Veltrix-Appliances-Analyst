"""chat answer payload: abstain flag, chart, citation audit fields

Revision ID: 20260326_0006
Revises: 20260326_0005
Create Date: 2026-12-09 23:20:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260326_0006"
down_revision: Union[str, Sequence[str], None] = "20260326_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "chat_messages",
        sa.Column("abstained", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "chat_messages",
        sa.Column("chart_payload", sa.JSON(), nullable=True),
    )
    op.add_column(
        "message_citations",
        sa.Column("doc_status", sa.String(length=32), nullable=False, server_default="final"),
    )
    op.add_column(
        "message_citations",
        sa.Column("snippet", sa.Text(), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("message_citations", "snippet")
    op.drop_column("message_citations", "doc_status")
    op.drop_column("chat_messages", "chart_payload")
    op.drop_column("chat_messages", "abstained")
