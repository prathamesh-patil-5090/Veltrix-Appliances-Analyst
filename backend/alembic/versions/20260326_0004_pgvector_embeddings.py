"""switch document_chunks.embedding from JSONB to pgvector(2048)

Revision ID: 20260326_0004
Revises: 20260326_0003
Create Date: 2026-03-26 00:30:00
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "20260326_0004"
down_revision: Union[str, Sequence[str], None] = "20260326_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        """
        ALTER TABLE document_chunks
        ALTER COLUMN embedding TYPE vector(2048)
        USING (
            CASE
                WHEN embedding IS NOT NULL
                 AND jsonb_typeof(embedding) = 'array'
                 AND jsonb_array_length(embedding) = 2048
                THEN (embedding::text)::vector(2048)
                ELSE NULL
            END
        )
        """
    )
    # pgvector's HNSW index caps float32 `vector` at 2000 dims, while `halfvec`
    # supports up to 4000 dims — ideal for 2048-dim nvidia/nemotron-3.5-embed-1b.
    op.execute(
        """
        CREATE INDEX ix_document_chunks_embedding_hnsw
        ON document_chunks
        USING hnsw ((embedding::halfvec(2048)) halfvec_cosine_ops)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw")
    op.execute(
        """
        ALTER TABLE document_chunks
        ALTER COLUMN embedding TYPE jsonb
        USING (
            CASE
                WHEN embedding IS NOT NULL THEN to_jsonb(embedding::real[])
                ELSE NULL
            END
        )
        """
    )
