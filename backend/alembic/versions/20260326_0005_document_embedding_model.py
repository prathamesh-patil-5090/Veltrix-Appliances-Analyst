"""store which embedding model produced a document's chunks

Revision ID: 20260326_0005
Revises: 20260326_0004
Create Date: 2026-03-26 00:40:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260326_0005"
down_revision: Union[str, Sequence[str], None] = "20260326_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("embedding_model", sa.String(length=128), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "embedding_model")
