"""User-scoped derived document analysis."""
import sqlalchemy as sa
from alembic import op, context

revision = "20261214_01"
down_revision = "20261212_01"
branch_labels = depends_on = None


def upgrade():
    if not context.is_offline_mode() and sa.inspect(op.get_bind()).has_table("document_intelligence"):
        return
    op.create_table("document_intelligence", sa.Column("key", sa.String(64), primary_key=True),
                    sa.Column("result", sa.JSON, nullable=False))


def downgrade():
    op.drop_table("document_intelligence")
