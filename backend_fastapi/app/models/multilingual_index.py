"""
MultilingualIndex — dedicated storage for BGE-M3 multilingual embeddings.

One row per (document, chunk).  Most documents fit in a single chunk (chunk_index=0).
Long judgments are split into overlapping chunks so no content is silently discarded.

This table is completely separate from legal_documents.embedding (all-MiniLM-L6-v2,
384-dim, English-only).  The two embedding spaces are never mixed.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Float,
    UniqueConstraint,
    Index,
    ForeignKey,
)

from app.core.database import Base


class MultilingualIndex(Base):
    """
    Stores one BGE-M3 embedding per document chunk.

    Columns
    -------
    id                  Auto-increment primary key.
    document_id         FK → legal_documents.id.  Cascade-delete safe (handled
                        in the indexing service; no DB-level cascade to keep
                        SQLite compatibility).
    embedding_vector    JSON-serialised list[float] — 1024-dim, L2-normalised.
    model_name          Model identifier, e.g. "BAAI/bge-m3".
    embedding_dim       Dimension of the stored vector (1024).
    document_language   Detected or declared language: "en", "ta", "hi", "unknown".
    chunk_index         0-based chunk position within the document.
    chunk_text          The actual text that was embedded (for audit / re-index).
    content_hash        SHA-256 of chunk_text — used to detect stale embeddings.
    indexed_at          UTC timestamp of when this row was created/updated.
    """

    __tablename__ = "multilingual_index"

    __table_args__ = (
        # One embedding per (document, chunk).  Enforces dedup and enables
        # targeted re-indexing of individual chunks.
        UniqueConstraint(
            "document_id",
            "chunk_index",
            "model_name",
            name="uq_ml_index_doc_chunk_model",
        ),
        # Fast lookup by document_id (used by search and re-index checks).
        Index("ix_ml_index_document_id", "document_id"),
        # Fast lookup by language (used by the multilingual search pipeline).
        Index("ix_ml_index_language", "document_language"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)

    document_id = Column(
        Integer,
        nullable=False,
        index=True,
    )

    embedding_vector = Column(
        Text,
        nullable=False,
        comment="JSON list[float] — 1024-dim L2-normalised BGE-M3 vector",
    )

    model_name = Column(
        String(128),
        nullable=False,
        default="BAAI/bge-m3",
    )

    embedding_dim = Column(
        Integer,
        nullable=False,
        default=1024,
    )

    document_language = Column(
        String(16),
        nullable=False,
        default="en",
        comment="ISO 639-1 code: en / ta / hi / unknown",
    )

    chunk_index = Column(
        Integer,
        nullable=False,
        default=0,
        comment="0-based position of this chunk within the document",
    )

    chunk_text = Column(
        Text,
        nullable=True,
        comment="The text that was embedded — kept for audit and re-index",
    )

    content_hash = Column(
        String(64),
        nullable=True,
        comment="SHA-256 hex of chunk_text — detects stale embeddings",
    )

    indexed_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
