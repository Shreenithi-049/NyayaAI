"""Add the user-scoped translation cache."""

from alembic import context, op
import sqlalchemy as sa

revision = "20261212_01"
down_revision = "20261211_01"
branch_labels = None
depends_on = None


def upgrade():
    # FastAPI also initializes missing tables from metadata on startup.
    if not context.is_offline_mode() and sa.inspect(op.get_bind()).has_table("translation_cache"):
        return
    op.create_table(
        "translation_cache",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("source_language", sa.String(2), nullable=False),
        sa.Column("target_language", sa.String(2), nullable=False),
        sa.Column("model_name", sa.String(160), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column("glossary_version", sa.String(64), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_translation_cache_user_id", "translation_cache", ["user_id"])


def downgrade():
    op.drop_table("translation_cache")
