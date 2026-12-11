"""LegalEntity model for storing extracted multilingual legal named entities."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)

from app.core.database import Base


class LegalEntity(Base):
    """Stores legal named entities extracted from documents in original Unicode text."""

    __tablename__ = "legal_entities"

    __table_args__ = (
        Index("ix_legal_entities_doc_type", "document_id", "entity_type"),
        Index("ix_legal_entities_doc_page", "document_id", "page_number"),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    document_id = Column(
        Integer,
        ForeignKey("legal_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    entity_text = Column(Text, nullable=False)
    entity_type = Column(String(64), nullable=False, index=True)
    source_language = Column(String(16), nullable=False, default="en")

    page_number = Column(Integer, nullable=True)
    start_offset = Column(Integer, nullable=True)
    end_offset = Column(Integer, nullable=True)

    extraction_method = Column(String(32), nullable=False, default="rule-based")
    confidence_score = Column(Float, nullable=True)
    verification_status = Column(String(32), nullable=False, default="unverified")
    is_uncertain = Column(Boolean, nullable=False, default=False)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "document_id": self.document_id,
            "entity_text": self.entity_text,
            "entity_type": self.entity_type,
            "source_language": self.source_language,
            "page_number": self.page_number,
            "start_offset": self.start_offset,
            "end_offset": self.end_offset,
            "extraction_method": self.extraction_method,
            "confidence_score": self.confidence_score,
            "verification_status": self.verification_status,
            "is_uncertain": self.is_uncertain,
        }
