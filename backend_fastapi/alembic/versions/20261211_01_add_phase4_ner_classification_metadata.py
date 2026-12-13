"""Add Phase 4 legal_entities table and document NER/classification metadata columns

Revision ID: 20261211_01
Revises: 20250115_01
Create Date: 2026-12-11
"""

from alembic import op
import sqlalchemy as sa


revision = "20261211_01"
down_revision = "20250115_01"
branch_labels = None
depends_on = None


def upgrade():
    # Phase 4 metadata, classification, quality & independent status columns on legal_documents
    op.add_column("legal_documents", sa.Column("file_hash", sa.String(length=64), nullable=True))
    op.add_column("legal_documents", sa.Column("extraction_quality", sa.String(length=32), nullable=True))
    op.add_column("legal_documents", sa.Column("ocr_status", sa.String(length=32), nullable=True))
    op.add_column("legal_documents", sa.Column("ocr_confidence", sa.Float(), nullable=True))
    op.add_column("legal_documents", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column("legal_documents", sa.Column("ner_status", sa.String(length=32), nullable=True))
    op.add_column("legal_documents", sa.Column("document_type", sa.String(length=64), nullable=True))
    op.add_column("legal_documents", sa.Column("classification_confidence", sa.Float(), nullable=True))
    op.add_column("legal_documents", sa.Column("classification_method", sa.String(length=32), nullable=True))
    op.add_column("legal_documents", sa.Column("classification_status", sa.String(length=32), nullable=True))
    op.add_column("legal_documents", sa.Column("classification_indicators", sa.Text(), nullable=True))
    op.add_column("legal_documents", sa.Column("indexing_status", sa.String(length=32), nullable=True))
    op.add_column("legal_documents", sa.Column("metadata_json", sa.Text(), nullable=True))
    op.add_column("legal_documents", sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))

    op.create_index("ix_legal_documents_file_hash", "legal_documents", ["file_hash"])
    op.create_index("ix_legal_documents_document_type", "legal_documents", ["document_type"])

    # Dedicated multilingual legal entities table
    op.create_table(
        "legal_entities",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("legal_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entity_text", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("source_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("start_offset", sa.Integer(), nullable=True),
        sa.Column("end_offset", sa.Integer(), nullable=True),
        sa.Column("extraction_method", sa.String(length=32), nullable=False, server_default="rule-based"),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="unverified"),
        sa.Column("is_uncertain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_legal_entities_id", "legal_entities", ["id"])
    op.create_index("ix_legal_entities_document_id", "legal_entities", ["document_id"])
    op.create_index("ix_legal_entities_entity_type", "legal_entities", ["entity_type"])
    op.create_index("ix_legal_entities_doc_type", "legal_entities", ["document_id", "entity_type"])
    op.create_index("ix_legal_entities_doc_page", "legal_entities", ["document_id", "page_number"])


def downgrade():
    op.drop_index("ix_legal_entities_doc_page", table_name="legal_entities")
    op.drop_index("ix_legal_entities_doc_type", table_name="legal_entities")
    op.drop_index("ix_legal_entities_entity_type", table_name="legal_entities")
    op.drop_index("ix_legal_entities_document_id", table_name="legal_entities")
    op.drop_index("ix_legal_entities_id", table_name="legal_entities")
    op.drop_table("legal_entities")

    op.drop_index("ix_legal_documents_document_type", table_name="legal_documents")
    op.drop_index("ix_legal_documents_file_hash", table_name="legal_documents")

    for col in (
        "processed_at",
        "metadata_json",
        "indexing_status",
        "classification_indicators",
        "classification_status",
        "classification_method",
        "classification_confidence",
        "document_type",
        "ner_status",
        "page_count",
        "ocr_confidence",
        "ocr_status",
        "extraction_quality",
        "file_hash",
    ):
        op.drop_column("legal_documents", col)
