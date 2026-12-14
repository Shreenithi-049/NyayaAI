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
import math
import re
import threading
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
_SCRIPT_THRESHOLD = 0.10


def detect_language(text: str) -> str:
    """Return 'ta', 'hi', 'en', or 'unknown' based on Unicode character ranges."""
    if not text or not text.strip():
        return "unknown"
    non_ws = sum(1 for c in text if not c.isspace())
    if non_ws == 0:
        return "unknown"
    tamil_count = sum(1 for c in text if _TAMIL_RANGE[0]      <= ord(c) <= _TAMIL_RANGE[1])
    deva_count  = sum(1 for c in text if _DEVANAGARI_RANGE[0] <= ord(c) <= _DEVANAGARI_RANGE[1])
    tamil_ratio = tamil_count / non_ws
    deva_ratio  = deva_count / non_ws
    if tamil_ratio > _SCRIPT_THRESHOLD and tamil_count >= deva_count:
        return "ta"
    if deva_ratio > _SCRIPT_THRESHOLD:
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

def _valid_vector(vector, dim):
    return (isinstance(vector, list) and len(vector) == dim
            and all(type(x) in (float, int) and abs(x) <= 1.001 and math.isfinite(x) for x in vector)
            and any(vector))


def _decode(raw, dim):
    try:
        vector = json.loads(raw)
        return vector if _valid_vector(vector, dim) else None
    except (TypeError, ValueError, RecursionError):
        return None


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


# ---------------------------------------------------------------------------
# Per-document lock registry (prevents concurrent indexing of same doc_id)
# ---------------------------------------------------------------------------

_locks_guard = threading.Lock()
_doc_locks: dict[int, threading.Lock] = {}


def _get_doc_lock(doc_id: int) -> threading.Lock:
    with _locks_guard:
        lock = _doc_locks.get(doc_id)
        if lock is None:
            lock = threading.Lock()
            _doc_locks[doc_id] = lock
        return lock


# ---------------------------------------------------------------------------
# Core indexing service
# ---------------------------------------------------------------------------

class MultilingualIndexingService:
    """
    Indexes LegalDocument rows into the multilingual_index table.

    Public API
    ----------
    index_document(db, doc, force=False)
        Index a single document atomically. Skips unchanged chunks unless
        force=True. Caller is responsible for calling db.commit() after this
        returns when chunks_failed == 0.

    ensure_indexed(db, doc, force=False)
        Safe, non-blocking wrapper for online ingestion and retry paths.
        Checks completeness, indexes if needed, and commits or rolls back
        without raising on failure.

    index_document_by_id(db, doc_id, force=False)
        Convenience wrapper that loads the document first.

    needs_indexing(db, doc, model_name=None) -> bool
        True when any expected chunk is missing, stale, wrong model, wrong
        language, wrong dimension, or stale rows remain.

    is_indexed(db, doc_id) -> bool
        True when the document exists and is completely indexed for the active
        model.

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
        Generate and stage BGE-M3 embeddings for *doc* atomically.

        All replacement embeddings are generated and validated before any
        existing valid chunks or prior-model rows are modified or deleted.
        If any chunk fails, nothing is staged so existing valid chunks remain
        untouched and retryability is preserved.

        Does NOT call db.commit() — the caller must commit when chunks_failed == 0.
        """
        doc_id = doc.id
        lock = _get_doc_lock(doc_id)

        with lock:
            text = _best_text(doc)
            if not text:
                logger.warning("ml_index: doc_id={} operation=index has no text — skipping", doc_id)
                return _result(doc_id, 0, 0, 0, "unknown")

            language     = detect_language(text)
            chunks       = _chunk_text(text)
            model        = multilingual_embedding_service.model_name
            expected_dim = multilingual_embedding_service.expected_dim
            total_chunks = len(chunks)

            # ── Query existing rows (current model + any prior models) ────
            try:
                all_rows = (
                    db.query(MultilingualIndex)
                    .filter(MultilingualIndex.document_id == doc_id)
                    .all()
                )
            except Exception as exc:
                logger.error(
                    "ml_index: doc_id={} operation=query_existing model={} expected_chunks={} error={}",
                    doc_id, model, total_chunks, exc,
                )
                return _result(doc_id, 0, 0, total_chunks, language)

            current_by_idx = {
                r.chunk_index: r for r in all_rows if r.model_name == model
            }
            other_model_rows = [r for r in all_rows if r.model_name != model]

            # ── Stage 1: Generate & validate all chunks in memory ─────────
            planned_updates: list[tuple[int, str, str, list[float]]] = []
            skipped = 0
            failed  = 0
            first_vector: list[float] | None = None

            pending = []
            for idx, chunk in enumerate(chunks):
                digest = _sha256(chunk)
                row = current_by_idx.get(idx)
                if (not force and row and row.content_hash == digest
                        and row.embedding_dim == expected_dim and row.document_language == language):
                    cached = _decode(row.embedding_vector, expected_dim)
                    if cached is not None:
                        if idx == 0:
                            first_vector = cached
                        skipped += 1
                        continue
                pending.append((idx, chunk, digest))

            for offset in range(0, len(pending), 4):
                group = pending[offset:offset + 4]
                for attempt in range(2):
                    try:
                        if len(group) > 1 and attempt == 0:
                            vectors = multilingual_embedding_service.embed_batch(
                                [entry[1] for entry in group]).tolist()
                        else:
                            vectors = [multilingual_embedding_service.embed(entry[1]) for entry in group]
                        if len(vectors) != len(group) or not all(
                                _valid_vector(v, expected_dim) for v in vectors):
                            raise ValueError("Invalid BGE-M3 vector")
                        break
                    except Exception as exc:
                        logger.warning("BGE-M3 doc={} batch={} attempt={} error={}",
                                       doc_id, offset, attempt + 1, type(exc).__name__)
                else:
                    failed += len(group)
                    break
                for (idx, chunk, digest), vector in zip(group, vectors):
                    if idx == 0:
                        first_vector = vector
                    planned_updates.append((idx, chunk, digest, vector))

            # ── Abort before any DB mutation if any chunk failed ──────────
            if failed > 0:
                logger.error(
                    "ml_index: doc_id={} operation=abort_partial model={} expected_chunks={} "
                    "succeeded={} failed={}",
                    doc_id, model, total_chunks, len(planned_updates) + skipped, failed,
                )
                return _result(doc_id, 0, skipped, failed, language)

            # ── Stage 2: Atomic DB update / stale cleanup ─────────────────
            now = datetime.now(timezone.utc)

            for chunk_idx, chunk, chunk_hash, vector in planned_updates:
                existing = current_by_idx.get(chunk_idx)
                vec_json = json.dumps(vector)
                if existing is not None:
                    existing.embedding_vector  = vec_json
                    existing.embedding_dim     = len(vector)
                    existing.document_language = language
                    existing.chunk_text        = chunk
                    existing.content_hash      = chunk_hash
                    existing.indexed_at        = now
                else:
                    db.add(
                        MultilingualIndex(
                            document_id       = doc_id,
                            embedding_vector  = vec_json,
                            model_name        = model,
                            embedding_dim     = len(vector),
                            document_language = language,
                            chunk_index       = chunk_idx,
                            chunk_text        = chunk,
                            content_hash      = chunk_hash,
                            indexed_at        = now,
                        )
                    )

            # Remove obsolete trailing chunks for the current model
            for idx, row in current_by_idx.items():
                if idx >= total_chunks:
                    db.delete(row)

            # Remove obsolete rows from previous models only after full success
            for row in other_model_rows:
                db.delete(row)

            # Sync chunk-0 vector to legal_documents.multilingual_embedding
            if first_vector is not None:
                need_sync = (
                    _decode(doc.multilingual_embedding, expected_dim) != first_vector
                    or any(idx == 0 for idx, _, _, _ in planned_updates)
                    or bool(other_model_rows)
                    or force
                )
                if need_sync:
                    doc.multilingual_embedding = json.dumps(first_vector)

            doc.indexing_status = "completed"
            return _result(doc_id, len(planned_updates), skipped, 0, language)

    def ensure_indexed(
        self,
        db: Session,
        doc: LegalDocument,
        force: bool = False,
    ) -> dict | None:
        """
        Safely ensure *doc* is completely indexed without breaking caller flow.

        Commits on full success; rolls back and logs on partial or full failure.
        Never raises.
        """
        doc_id = getattr(doc, "id", None)
        model  = multilingual_embedding_service.model_name
        try:
            if not force and not self.needs_indexing(db, doc, model_name=model):
                if doc.indexing_status != "completed" and _best_text(doc):
                    doc.indexing_status = "completed"
                    db.commit()
                return None

            result = self.index_document(db, doc, force=force)
            if result["chunks_failed"] == 0:
                db.commit()
                logger.info(
                    "ml_index: doc_id={} operation=ensure_indexed model={} "
                    "chunks_indexed={} chunks_skipped={} lang={}",
                    doc_id, model, result["chunks_indexed"],
                    result["chunks_skipped"], result["language"],
                )
            else:
                db.rollback()
                if self.needs_indexing(db, doc):
                    doc.indexing_status = "failed"
                    db.commit()
                logger.warning(
                    "ml_index: doc_id={} operation=ensure_indexed_incomplete model={} "
                    "chunks_failed={} — rolled back for retry",
                    doc_id, model, result["chunks_failed"],
                )
            return result
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            logger.error(
                "ml_index: doc_id={} operation=ensure_indexed_error model={} error={}",
                doc_id, model, exc,
            )
            return None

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

    def needs_indexing(
        self,
        db: Session,
        doc: LegalDocument,
        model_name: str | None = None,
    ) -> bool:
        """
        Return True if *doc* is missing complete, up-to-date multilingual index
        rows for the active model, chunking configuration, and content.
        """
        text = _best_text(doc)
        if not text:
            return False

        if not doc.multilingual_embedding:
            return True

        model         = model_name or multilingual_embedding_service.model_name
        expected_dim  = multilingual_embedding_service.expected_dim
        expected_lang = detect_language(text)
        chunks        = _chunk_text(text)
        expected_hashes = [_sha256(c) for c in chunks]

        rows = (
            db.query(
                MultilingualIndex.chunk_index,
                MultilingualIndex.model_name,
                MultilingualIndex.embedding_dim,
                MultilingualIndex.document_language,
                MultilingualIndex.content_hash,
                MultilingualIndex.embedding_vector,
            )
            .filter(MultilingualIndex.document_id == doc.id)
            .order_by(MultilingualIndex.chunk_index)
            .all()
        )

        if len(rows) != len(chunks):
            return True

        for i, row in enumerate(rows):
            if (
                row.chunk_index != i
                or row.model_name != model
                or row.embedding_dim != expected_dim
                or row.document_language != expected_lang
                or row.content_hash != expected_hashes[i]
                or _decode(row.embedding_vector, expected_dim) is None
                or (i == 0 and _decode(doc.multilingual_embedding, expected_dim) != _decode(row.embedding_vector, expected_dim))
            ):
                return True

        return False

    def is_indexed(self, db: Session, doc_id: int) -> bool:
        doc = db.get(LegalDocument, doc_id)
        if not doc:
            return False
        if not _best_text(doc):
            return False
        return not self.needs_indexing(db, doc)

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
