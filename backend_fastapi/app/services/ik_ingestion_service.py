"""Interactive provider ingestion uses the same transactional writer as acquisition."""
from sqlalchemy.orm import Session

from app.models.legal_document import LegalDocument
from app.repositories import document_repository
from app.services.acquisition import Unavailable
from app.services.acquisition_repository import Repository
from app.services.indian_kanoon_service import fetch_document_metadata
from app.services.multilingual_indexing_service import multilingual_indexing_service
from app.services.pdf_download_service import generate_pdf_from_text
from app.services.pdf_processor import generate_summary


def save_metadata(db, tid, metadata, hit=None, *, pdf=False):
    """Translate the interactive API shape without falling back to a snippet."""
    hit = hit or {}
    body = {
        "tid": metadata.get("doc_id", tid),
        "title": metadata.get("title") or hit.get("title"),
        "doc": metadata.get("judgment_text") or "",
        "docsource": metadata.get("court") or hit.get("court"),
        "publishdate": metadata.get("date") or str(hit.get("year") or ""),
        "citation": metadata.get("citation") or hit.get("citation"),
    }
    try:
        state, doc = Repository.publish(db, tid, {}, body)
        if state in ("inserted", "updated"):
            doc.summary = generate_summary(doc.judgment_text)
            if metadata.get("judges") and not doc.judges:
                doc.judges = metadata["judges"]
        if pdf and not doc.pdf_path:
            revision = document_repository.content_hash(doc.judgment_text)[:16]
            path = generate_pdf_from_text(doc.title, doc.judgment_text, f"{doc.external_id}_{revision}")
            if path:
                doc.file_path = doc.pdf_path = path
                doc.file_type = "PDF"
        db.commit()
        return doc
    except Exception:
        db.rollback()
        raise


def ingest_ik_result(db: Session, ik_result: dict) -> LegalDocument | None:
    tid = document_repository.normalize_tid(ik_result.get("doc_id"))
    if not tid:
        return None
    existing = document_repository.get_by_external_id(db, tid)
    if existing and (existing.judgment_text or "").strip():
        multilingual_indexing_service.ensure_indexed(db, existing)
        return existing
    metadata = fetch_document_metadata(tid)
    if not metadata:
        return existing
    try:
        return save_metadata(db, tid, metadata, ik_result, pdf=True)
    except Unavailable:
        return existing
