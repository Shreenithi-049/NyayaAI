from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from app.core.database import Base


class TranslationCache(Base):
    __tablename__ = "translation_cache"

    key = Column(String(64), primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    source_hash = Column(String(64), nullable=False)
    source_language = Column(String(2), nullable=False)
    target_language = Column(String(2), nullable=False)
    model_name = Column(String(160), nullable=False)
    model_version = Column(String(64), nullable=False)
    glossary_version = Column(String(64), nullable=False)
    translated_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
