"""create multilingual_index table

Revision ID: 20260824_01
Revises: 20260823_01
Create Date: 2026-08-24
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import Integer

revision = "20260824_01"
down_revision = "20260823_01"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "multilingual_index",
        sa.Column("id",                Integer(),      primary_key=True, autoincrement=True),
        sa.Column("document_id",       sa.Integer(),   nullable=False),
        sa.Column("embedding_vector",  sa.Text(),      nullable=False),
        sa.Column("model_name",        sa.String(128), nullable=False, server_default="BAAI/bge-m3"),
        sa.Column("embedding_dim",     sa.Integer(),   nullable=False, server_default="1024"),
        sa.Column("document_language", sa.String(16),  nullable=False, server_default="en"),
        sa.Column("chunk_index",       sa.Integer(),   nullable=False, server_default="0"),
        sa.Column("chunk_text",        sa.Text(),      nullable=True),
        sa.Column("content_hash",      sa.String(64),  nullable=True),
        sa.Column("indexed_at",        sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "document_id", "chunk_index", "model_name",
            name="uq_ml_index_doc_chunk_model",
        ),
    )
    op.create_index("ix_ml_index_document_id", "multilingual_index", ["document_id"])
    op.create_index("ix_ml_index_language",    "multilingual_index", ["document_language"])


def downgrade():
    op.drop_index("ix_ml_index_language",    table_name="multilingual_index")
    op.drop_index("ix_ml_index_document_id", table_name="multilingual_index")
    op.drop_table("multilingual_index")
