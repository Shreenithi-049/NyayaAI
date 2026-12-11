"""Background processing jobs for multilingual document extraction."""

import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Enum, DateTime, Float, JSON
from app.core.database import Base


class JobType(str, enum.Enum):
    PDF_EXTRACTION = "pdf_extraction"
    DOCUMENT_PROCESSING = "document_processing"
    MULTILINGUAL_INDEXING = "multilingual_indexing"
    EMBEDDING_GENERATION = "embedding_generation"


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ProcessingJob(Base):
    """Track background processing jobs with retry support."""
    __tablename__ = "processing_jobs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    job_type = Column(Enum(JobType), nullable=False, index=True)
    status = Column(Enum(JobStatus), nullable=False, default=JobStatus.PENDING, index=True)

    # Reference to document being processed
    document_id = Column(Integer, nullable=True, index=True)
    file_path = Column(String, nullable=True)
    file_hash = Column(String(64), nullable=True, index=True)

    # Processing details
    attempts = Column(Integer, default=0)
    max_attempts = Column(Integer, default=3)
    current_stage = Column(String, nullable=True)
    last_error = Column(Text, nullable=True)

    # Result metadata
    result_summary = Column(Text, nullable=True)  # JSON summary of extraction
    processing_time_seconds = Column(Float, nullable=True)

    # Language/extraction metadata
    detected_language = Column(String, nullable=True)
    extraction_method = Column(String, nullable=True)
    confidence_score = Column(Float, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Additional metadata (named job_metadata to avoid SQLAlchemy Declarative reserved 'metadata')
    job_metadata = Column("metadata", JSON, nullable=True)
