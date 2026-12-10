"""chat session display name

Revision ID: 20260326_0007
Revises: 20260326_0006
Create Date: 2026-12-09 23:40:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260326_0007"
down_revision: Union[str, Sequence[str], None] = "20260326_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("chat_sessions", sa.Column("session_name", sa.String(length=160), nullable=True))


def downgrade() -> None:
    op.drop_column("chat_sessions", "session_name")
