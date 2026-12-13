"""add multilingual_embedding column to legal_documents

Revision ID: 20260823_01
Revises: 20260822_01
Create Date: 2026-08-23
"""

from alembic import op
import sqlalchemy as sa

revision = "20260823_01"
down_revision = "20260822_01"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "legal_documents",
        sa.Column("multilingual_embedding", sa.Text(), nullable=True),
    )


def downgrade():
    op.drop_column("legal_documents", "multilingual_embedding")
