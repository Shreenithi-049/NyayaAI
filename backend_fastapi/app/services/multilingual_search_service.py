"""
Multilingual Semantic Search Service — BAAI/bge-m3 (1024-dim)

Retrieves relevant legal judgments across English, Tamil, and Hindi using
cosine similarity over the dedicated `multilingual_index` table.

This service never imports EmbeddingService (all-MiniLM-L6-v2, 384-dim) and
never reads `legal_documents.embedding`, keeping the two embedding spaces
completely isolated.
"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

import numpy as np
from loguru import logger
from sqlalchemy.orm import Session, load_only

from app.models.legal_document import LegalDocument
from app.repositories.document_repository import searchable_source
from app.services.multilingual_indexing_service import multilingual_indexing_service as bge_index
from app.models.multilingual_index import MultilingualIndex
from app.services.multilingual_embedding_service import multilingual_embedding_service
from app.services.document_display_type import display_document_type
from app.services.query_intelligence import understand, rank, expansions, words, evidence_terms, provision_offset
from app.services.legal_document_presentation import clean_overview
from app.services.multilingual_indexing_service import detect_language

SUPPORTED_QUERY_LANGUAGES = {"en", "ta", "hi", "auto"}
SUPPORTED_DOCUMENT_LANGUAGES = {"en", "ta", "hi"}
DEFAULT_TOP_K = 10
MAX_TOP_K = 50
_SNIPPET_MAX_CHARS = 400


class MultilingualSearchService:
    """
    Semantic retrieval across `multilingual_index` using BGE-M3 embeddings.

    Public API
    ----------
    search(db, query, query_language=None, document_language=None, top_k=10) -> dict
    """

    def search(
        self,
        db: Session,
        query: str,
        query_language: Optional[str] = "auto",
        document_language: Optional[str] = None,
        top_k: int = DEFAULT_TOP_K,
        *, official_only: bool = False, plan=None, mini=None,
    ) -> dict[str, Any]:
        """
        Execute multilingual semantic search and return ranked unique documents.

        Raises ValueError for invalid inputs.
        Raises RuntimeError if query embedding generation fails.
        """
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            raise ValueError("Query must not be empty.")

        if not isinstance(top_k, int) or top_k < 1 or top_k > MAX_TOP_K:
            raise ValueError(f"top_k must be an integer between 1 and {MAX_TOP_K}.")

        resolved_query_lang = self._resolve_query_language(cleaned_query, query_language)

        if document_language is not None and document_language not in SUPPORTED_DOCUMENT_LANGUAGES:
            raise ValueError(
                f"Unsupported document_language '{document_language}'. "
                f"Supported: {sorted(SUPPORTED_DOCUMENT_LANGUAGES)}"
            )

        active_model = multilingual_embedding_service.model_name
        expected_dim = multilingual_embedding_service.expected_dim

        if official_only and plan is None:
            courts = [c for c, in db.query(LegalDocument.court).filter(searchable_source()).distinct()]
            plan = understand(cleaned_query, courts)
        info = {"query": cleaned_query, "query_language": resolved_query_lang,
                "document_language_filter": document_language, "model_name": active_model,
                "embedding_dim": expected_dim, "top_k": top_k}
        if plan and plan.ambiguous:
            return {**info, "total_results": 0, "results": [], "status": "clarify", "strategy": plan.strategy}

        # Generate query embedding exclusively with the multilingual model
        query_vector = multilingual_embedding_service.embed(cleaned_query)
        if not query_vector or len(query_vector) != expected_dim:
            raise RuntimeError(
                f"Query embedding failed or returned invalid dimension "
                f"(expected {expected_dim})."
            )

        q_arr = np.asarray(query_vector, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_arr))
        if q_norm == 0.0 or not np.all(np.isfinite(q_arr)):
            raise RuntimeError("Query embedding vector is invalid or zero-norm.")

        # Score independent clauses against the same streamed vectors. The original
        # question remains the anchor, so one generic clause cannot dominate.
        variants = []
        if plan:
            vocabulary = set()
            if plan.strategy in ("semantic", "multiple"):
                for title, description in db.query(LegalDocument.title, LegalDocument.description).filter(
                        searchable_source()).yield_per(128):
                    vocabulary.update(words(title))
                    vocabulary.update(words((description or "")[:500]))
            parts = list(plan.parts) + expansions(plan, vocabulary)
            if parts:
                variants = list(multilingual_embedding_service.embed_batch(parts))

        # Query only compatible multilingual embeddings (same model_name and embedding_dim)
        provisions = plan.provisions if plan else ()
        fields = [MultilingualIndex.id, MultilingualIndex.document_id, MultilingualIndex.embedding_vector]
        if provisions:
            fields.append(MultilingualIndex.chunk_text)
        stmt = (
            db.query(*fields)
            .join(LegalDocument, MultilingualIndex.document_id == LegalDocument.id)
            .filter(
                MultilingualIndex.model_name == active_model,
                MultilingualIndex.embedding_dim == expected_dim,
                MultilingualIndex.embedding_vector.isnot(None),
            )
        )
        if official_only:
            stmt = stmt.filter(searchable_source())
        if document_language is not None:
            stmt = stmt.filter(MultilingualIndex.document_language == document_language)

        # Stream only vectors and IDs. Loading full judgment text for every chunk can exhaust memory.
        best_by_doc: dict[int, tuple[float, int]] = {}
        offsets = {}
        for chunk_id, document_id, vector, *text in stmt.yield_per(128):
            d_arr = _parse_compatible_vector(vector, expected_dim, chunk_id, document_id)
            if d_arr is None:
                continue

            similarity = _cosine_similarity(q_arr, q_norm, d_arr)
            if similarity is None:
                continue

            if variants:
                strongest = max(float(np.dot(v, d_arr) / max(1e-9, np.linalg.norm(v) * np.linalg.norm(d_arr))) for v in variants)
                similarity = max(similarity, .55 * similarity + .45 * strongest)
            if provisions:
                offset = provision_offset(text[0], provisions)
                if offset is not None:
                    offsets[chunk_id] = offset
            existing = best_by_doc.get(document_id)
            # Prefer direct evidence, retaining the actual cosine for the response.
            if existing is None or (chunk_id in offsets, similarity, -chunk_id) > (
                    existing[1] in offsets, existing[0], -existing[1]):
                best_by_doc[document_id] = (similarity, chunk_id)

        ranked = sorted(best_by_doc.items(), key=lambda item: (-item[1][0], item[0]))
        if not plan:
            ranked = ranked[:top_k]
        results = []
        # Bound SQL parameter counts even for large historical acquisitions.
        for start in range(0, len(ranked), 400):
            batch = ranked[start:start + 400]
            scores = {chunk_id: value for _, (value, chunk_id) in batch}
            selected = (
                db.query(MultilingualIndex, LegalDocument)
                .join(LegalDocument, MultilingualIndex.document_id == LegalDocument.id)
                .filter(MultilingualIndex.id.in_(list(scores)))
                # The scoring pass already consumed the vectors. Avoid reloading
                # them or the unrelated analysis payloads for every candidate.
                .options(
                    load_only(MultilingualIndex.id, MultilingualIndex.chunk_index,
                              MultilingualIndex.chunk_text, MultilingualIndex.document_language),
                    load_only(LegalDocument.id, LegalDocument.external_id, LegalDocument.title,
                              LegalDocument.case_name, LegalDocument.court, LegalDocument.citation,
                              LegalDocument.year, LegalDocument.category, LegalDocument.document_type,
                              LegalDocument.detected_language, LegalDocument.source, LegalDocument.document_url,
                              LegalDocument.summary, LegalDocument.description,
                              LegalDocument.judgment_text, LegalDocument.extracted_text),
                )
            )
            by_chunk = {chunk.id: _format_result(doc, chunk, scores[chunk.id], active_model,
                                                  offsets.get(chunk.id))
                        for chunk, doc in selected.yield_per(32)}
            results.extend(by_chunk[key] for key in scores if key in by_chunk)

        if plan:
            def eligible(row):
                return bge_index.is_indexed(db, row["document_id"])
            results = rank(plan, results, top_k, mini, eligible if official_only else None)
        for item in results:
            item.pop("header", None)
        return {
            "status": "found" if results else "insufficient",
            "strategy": plan.strategy if plan else "semantic",
            "issues": list(plan.parts) if plan else [],
            "concepts": evidence_terms(results) if plan else [],
            "query": cleaned_query,
            "query_language": resolved_query_lang,
            "document_language_filter": document_language,
            "model_name": active_model,
            "embedding_dim": expected_dim,
            "top_k": top_k,
            "total_results": len(results),
            "results": results,
        }

    @staticmethod
    def _resolve_query_language(query: str, query_language: Optional[str]) -> str:
        if query_language is None or query_language == "auto":
            return detect_language(query)
        if query_language not in SUPPORTED_QUERY_LANGUAGES:
            raise ValueError(
                f"Unsupported query_language '{query_language}'. "
                f"Supported: {sorted(SUPPORTED_QUERY_LANGUAGES)}"
            )
        return query_language


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_compatible_vector(
    raw_json: Optional[str],
    expected_dim: int,
    row_id: int,
    doc_id: int,
) -> Optional[np.ndarray]:
    """Parse and validate a stored JSON vector; return None if missing or incompatible."""
    if not raw_json:
        return None
    try:
        parsed = json.loads(raw_json)
        if not isinstance(parsed, list) or len(parsed) != expected_dim:
            logger.warning(
                "ml_search: skipping incompatible vector row_id={} doc_id={} dim={}",
                row_id, doc_id, len(parsed) if isinstance(parsed, list) else type(parsed).__name__,
            )
            return None
        arr = np.asarray(parsed, dtype=np.float32)
        if not np.all(np.isfinite(arr)):
            logger.warning("ml_search: skipping non-finite vector row_id={} doc_id={}", row_id, doc_id)
            return None
        return arr
    except Exception as exc:
        logger.warning("ml_search: failed to parse vector row_id={} doc_id={}: {}", row_id, doc_id, exc)
        return None


def _cosine_similarity(
    q_arr: np.ndarray,
    q_norm: float,
    d_arr: np.ndarray,
) -> Optional[float]:
    d_norm = float(np.linalg.norm(d_arr))
    if d_norm == 0.0:
        return None
    score = float(np.dot(q_arr, d_arr) / (q_norm * d_norm))
    if not np.isfinite(score):
        return None
    return max(-1.0, min(1.0, score))


def _clean_title(doc: LegalDocument) -> str:
    raw = (doc.case_name or doc.title or "").strip()
    cleaned = re.sub(r"<[^>]+>", "", raw).strip()
    return cleaned or f"Document #{doc.id}"


def _extract_case_number(doc: LegalDocument) -> Optional[str]:
    """Extract case number from judgment header if present, else fall back to citation."""
    header = (doc.judgment_text or doc.extracted_text or "")[:2000]
    if header:
        m = re.search(r"Case\s*:?\s*-+\s*([^\n]{3,80})", header, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        m = re.search(
            r"\b((?:Criminal|Civil|Writ|Special\s+Leave)\s+"
            r"(?:Appeal|Petition|Writ|Revision|Misc\.?)\s*(?:\([^)]+\))?\s*"
            r"No\.?\s*-?\s*\d+(?:\s*of\s*\d{4})?)",
            header,
            re.IGNORECASE,
        )
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip()
    citation = (doc.citation or "").strip()
    return citation or None


def _resolve_source_url(doc: LegalDocument) -> Optional[str]:
    if doc.document_url and doc.document_url.strip():
        return doc.document_url.strip()
    if doc.source and doc.source.strip().startswith(("http://", "https://")):
        return doc.source.strip()
    if doc.external_id and doc.external_id.strip():
        return f"https://indiankanoon.org/doc/{doc.external_id.strip()}/"
    return None


def _format_result(
    doc: LegalDocument,
    idx_row: MultilingualIndex,
    raw_score: float,
    model_name: str,
    offset: int | None = None,
) -> dict[str, Any]:
    summary = clean_overview(doc.summary, doc.title)
    snippet = (clean_overview(idx_row.chunk_text, doc.title)
               or clean_overview(doc.description, doc.title) or summary or "")
    if offset is not None:
        start = max(0, offset - 90)
        snippet = ("..." if start else "") + " ".join(idx_row.chunk_text[start:start + 600].split())
    if len(snippet) > _SNIPPET_MAX_CHARS:
        prefix = snippet[:_SNIPPET_MAX_CHARS]
        boundary = max(prefix.rfind(";"), prefix.rfind(". "), prefix.rfind("।"))
        snippet = (prefix[:boundary + 1] if boundary > 160 else prefix.rsplit(None, 1)[0]).rstrip() + "..."

    return {
        "header": (doc.judgment_text or doc.extracted_text or "")[:1400],
        "document_id": doc.id,
        "doc_id": doc.external_id or f"local-{doc.id}",
        "external_id": doc.external_id,
        "title": _clean_title(doc),
        "case_name": (doc.case_name or "").strip() or None,
        "court": (doc.court or "").strip() or None,
        "case_number": _extract_case_number(doc),
        "citation": (doc.citation or "").strip() or None,
        "year": doc.year,
        "category": doc.category.value if doc.category else None,
        "document_type": doc.document_type,
        "display_document_type": display_document_type(
            doc.title, doc.category.value if doc.category else None, doc.document_type, doc.court,
        ),
        "detected_language": doc.detected_language,
        "document_language": idx_row.document_language,
        "similarity_score": round(raw_score, 6),
        "similarity_percent": round(raw_score * 100.0, 2),
        "source": (doc.source or "").strip() or None,
        "source_url": _resolve_source_url(doc),
        "matched_chunk_index": idx_row.chunk_index,
        "matched_snippet": snippet or None,
        "summary": summary if summary != snippet else None,
        "model_name": model_name,
    }


multilingual_search_service = MultilingualSearchService()
