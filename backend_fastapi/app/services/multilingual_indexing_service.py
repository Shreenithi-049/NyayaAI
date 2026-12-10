"""
Multilingual Indexing Service

Responsible for:
- Extracting the best available text from a LegalDocument.
- Splitting long texts into overlapping chunks so no content is discarded.
- Detecting document language (English / Tamil / Hindi / unknown).
- Generating BGE-M3 embeddings via MultilingualEmbeddingService.
- Writing rows to the multilingual_index table with full provenance metadata.
- Preventing duplicate indexing via content_hash comparison.
- Supporting re-indexing when document content or the model changes.

This service never reads or writes legal_documents.embedding (all-MiniLM-L6-v2).
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone

from loguru import logger
from sqlalchemy.orm import Session

from app.models.legal_document import LegalDocument
from app.models.multilingual_index import MultilingualIndex
from app.services.multilingual_embedding_service import multilingual_embedding_service

# ---------------------------------------------------------------------------
# Chunking configuration
# ---------------------------------------------------------------------------

CHUNK_SIZE    = 6000   # characters per chunk
CHUNK_OVERLAP = 500    # overlap between consecutive chunks


# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

_TAMIL_RANGE      = (0x0B80, 0x0BFF)
_DEVANAGARI_RANGE = (0x0900, 0x097F)


def detect_language(text: str) -> str:
    """Return 'ta', 'hi', or 'en' based on Unicode character ranges."""
    if not text:
        return "unknown"
    total = len(text)
    tamil_count = sum(1 for c in text if _TAMIL_RANGE[0]      <= ord(c) <= _TAMIL_RANGE[1])
    deva_count  = sum(1 for c in text if _DEVANAGARI_RANGE[0] <= ord(c) <= _DEVANAGARI_RANGE[1])
    if tamil_count / total > 0.05:
        return "ta"
    if deva_count / total > 0.05:
        return "hi"
    return "en"


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------

def _best_text(doc: LegalDocument) -> str:
    """Return the richest available text, stripping HTML tags."""
    raw = (
        doc.judgment_text
        or doc.extracted_text
        or doc.description
        or doc.summary
        or doc.title
        or ""
    )
    return re.sub(r"<[^>]+>", " ", raw).strip()


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def _chunk_text(text: str) -> list[str]:
    """Split text into overlapping chunks. Always returns at least one element."""
    if len(text) <= CHUNK_SIZE:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        chunks.append(text[start: start + CHUNK_SIZE])
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


# ---------------------------------------------------------------------------
# Content hash
# ---------------------------------------------------------------------------

def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


# ---------------------------------------------------------------------------
# Core indexing service
# ---------------------------------------------------------------------------

class MultilingualIndexingService:
    """
    Indexes LegalDocument rows into the multilingual_index table.

    Public API
    ----------
    index_document(db, doc, force=False)
        Index a single document. Skips unchanged chunks unless force=True.
        Caller is responsible for calling db.commit() after this returns.

    index_document_by_id(db, doc_id, force=False)
        Convenience wrapper that loads the document first.

    is_indexed(db, doc_id) -> bool

    delete_index(db, doc_id) -> int
        Remove all index rows for a document.
    """

    def index_document(
        self,
        db: Session,
        doc: LegalDocument,
        force: bool = False,
    ) -> dict:
        """
        Generate and stage BGE-M3 embeddings for *doc*.

        Does NOT call db.commit() — the caller must commit.
        Uses db.add() only; no intermediate flush() calls to avoid
        SQLite PendingRollbackError on lock contention.

        Returns::

            {
                "document_id":    int,
                "chunks_indexed": int,
                "chunks_skipped": int,
                "chunks_failed":  int,
                "language":       str,
            }
        """
        # Capture id immediately — do not access doc attributes after any
        # exception because the session may expire them.
        doc_id = doc.id

        text = _best_text(doc)
        if not text:
            logger.warning("ml_index: doc_id={} has no text — skipping", doc_id)
            return _result(doc_id, 0, 0, 0, "unknown")

        language = detect_language(text)
        chunks   = _chunk_text(text)
        model    = multilingual_embedding_service.model_name

        indexed = skipped = failed = 0
        first_vector: list[float] | None = None

        for chunk_idx, chunk in enumerate(chunks):
            chunk_hash = _sha256(chunk)

            # ── Check for existing row ────────────────────────────────────
            try:
                existing = (
                    db.query(MultilingualIndex)
                    .filter(
                        MultilingualIndex.document_id == doc_id,
                        MultilingualIndex.chunk_index  == chunk_idx,
                        MultilingualIndex.model_name   == model,
                    )
                    .first()
                )
            except Exception as exc:
                logger.error("ml_index: query failed doc_id={} chunk={}: {}", doc_id, chunk_idx, exc)
                failed += 1
                continue

            if existing and not force and existing.content_hash == chunk_hash:
                # Unchanged — skip
                if chunk_idx == 0 and existing.embedding_vector:
                    try:
                        first_vector = json.loads(existing.embedding_vector)
                    except Exception:
                        pass
                skipped += 1
                continue

            # ── Generate embedding ────────────────────────────────────────
            try:
                vector = multilingual_embedding_service.embed(chunk)
            except Exception as exc:
                logger.error("ml_index: embed failed doc_id={} chunk={}: {}", doc_id, chunk_idx, exc)
                failed += 1
                continue

            if chunk_idx == 0:
                first_vector = vector

            now = datetime.now(timezone.utc)

            if existing:
                # Update in place — mutate the mapped object, no flush needed
                existing.embedding_vector  = json.dumps(vector)
                existing.embedding_dim     = len(vector)
                existing.document_language = language
                existing.chunk_text        = chunk
                existing.content_hash      = chunk_hash
                existing.indexed_at        = now
            else:
                row = MultilingualIndex(
                    document_id       = doc_id,
                    embedding_vector  = json.dumps(vector),
                    model_name        = model,
                    embedding_dim     = len(vector),
                    document_language = language,
                    chunk_index       = chunk_idx,
                    chunk_text        = chunk,
                    content_hash      = chunk_hash,
                    indexed_at        = now,
                )
                db.add(row)

            indexed += 1

        # ── Sync first-chunk vector to legal_documents.multilingual_embedding ──
        # This keeps the simple column-based search path working without a join.
        if first_vector is not None:
            try:
                doc.multilingual_embedding = json.dumps(first_vector)
            except Exception as exc:
                logger.warning("ml_index: could not sync multilingual_embedding doc_id={}: {}", doc_id, exc)

        return _result(doc_id, indexed, skipped, failed, language)

    def index_document_by_id(
        self,
        db: Session,
        doc_id: int,
        force: bool = False,
    ) -> dict:
        doc = db.get(LegalDocument, doc_id)
        if not doc:
            return _result(doc_id, 0, 0, 1, "unknown")
        return self.index_document(db, doc, force=force)

    def is_indexed(self, db: Session, doc_id: int) -> bool:
        return (
            db.query(MultilingualIndex.id)
            .filter(MultilingualIndex.document_id == doc_id)
            .first()
        ) is not None

    def delete_index(self, db: Session, doc_id: int) -> int:
        rows = (
            db.query(MultilingualIndex)
            .filter(MultilingualIndex.document_id == doc_id)
            .all()
        )
        count = len(rows)
        for row in rows:
            db.delete(row)
        return count


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _result(doc_id, indexed, skipped, failed, language) -> dict:
    return {
        "document_id":    doc_id,
        "chunks_indexed": indexed,
        "chunks_skipped": skipped,
        "chunks_failed":  failed,
        "language":       language,
    }


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

multilingual_indexing_service = MultilingualIndexingService()
