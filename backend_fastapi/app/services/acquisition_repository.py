"""Publish a new provider document and its two indexes in one transaction."""
import json
import math


from app.models.legal_document import DocumentCategory, LegalDocument
from app.repositories.document_repository import content_hash, get_by_external_id, lock_provider_write, normalize_tid
from app.services.acquisition import Pause, Unavailable
from app.services.case_processing_service import process_judgment
from app.services.document_display_type import display_document_type
from app.services.indian_kanoon_service import _clean_judgment_html, _extract_year, _strip_html
from app.services.multilingual_indexing_service import multilingual_indexing_service


class Repository:
    def __init__(self, sessions):
        self.sessions = sessions

    def exists(self, tid):
        with self.sessions() as db:
            doc = get_by_external_id(db, tid)
            return bool(doc and (doc.judgment_text or "").strip())

    def save(self, tid, hit, body):
        with self.sessions() as db, db.begin():
            state, _ = self.publish(db, tid, hit, body)
            return state

    @staticmethod
    def publish(db, tid, hit, body):
        """Caller owns commit. Serialize competing provider writers before comparing text."""
        tid = normalize_tid(tid)
        if not tid or normalize_tid(body.get("tid", tid)) != tid:
            raise Unavailable("Invalid provider ID")
        title = _strip_html(body.get("title") or hit.get("title") or "")
        text = _clean_judgment_html(body.get("doc") or "")
        if not title or not text:
            raise Unavailable("Missing title or readable body")
        from app.services.legal_document_processor import legal_document_processor
        court = body.get("docsource") or hit.get("docsource") or ""
        published = body.get("publishdate") or hit.get("publishdate") or ""
        kind = display_document_type(title, "judgment", court=court)
        statute = kind in ("act", "statutory_provision") or court.lower().endswith((" - act", " - section"))
        cleaned = legal_document_processor.clean_judgment_text(text)
        if not cleaned:
            raise Unavailable("Empty processed body")
        lock_provider_write(db, tid)
        existing = get_by_external_id(db, tid)
        if existing:
            db.refresh(existing)
            if content_hash(existing.judgment_text) == content_hash(cleaned):
                # Only authoritative detail fields can change stored metadata here.
                changes = {"court": body.get("docsource"),
                           "judgment_date": body.get("publishdate"),
                           "year": _extract_year(body.get("publishdate") or ""),
                           "citation": body.get("citation")}
                if body.get("title") and title != "Untitled":
                    changes["title"] = title
                changed = False
                for field, value in changes.items():
                    if value and isinstance(value, (str, int)) and getattr(existing, field) != value:
                        if field == "title":
                            if existing.case_name == existing.title:
                                existing.case_name = value
                            existing.file_path = existing.pdf_path = None
                            existing.file_type = "JSON"
                        setattr(existing, field, value)
                        changed = True
                if multilingual_indexing_service.needs_indexing(db, existing):
                    result = multilingual_indexing_service.index_document(db, existing)
                    db.flush()
                    if result["chunks_failed"] or multilingual_indexing_service.needs_indexing(db, existing):
                        raise Pause("Incomplete multilingual index. Document rolled back")
                    existing.indexing_status = "completed"
                    return "repaired", existing
                existing.indexing_status = "completed"
                return ("metadata" if changed else "unchanged"), existing
        return Repository.store(db, existing, tid, title, court, published, kind, statute, text,
                                body.get("citation") or hit.get("citation"))

    @staticmethod
    def store(db, existing, tid, title, court, published, kind, statute, text, citation, public=None):
        from app.services.legal_document_processor import legal_document_processor
        processed = legal_document_processor.process(text, {"title": title, "court": court, "date": published})
        vector = processed["embedding"]
        if not processed["text"]:
            raise Unavailable("Empty processed body")
        if len(vector) != 384 or not all(map(math.isfinite, vector)) or not any(vector):
            raise Pause("Invalid English embedding")
        doc = LegalDocument(
            external_id=tid, source="dattam_" + public["dataset"] if public else "indian_kanoon",
            source_file=public["key"] if public else f"ik_{tid}.pdf",
            document_url=public["url"] if public else f"https://indiankanoon.org/doc/{tid}/",
            file_type="PDF" if public else "JSON",
            title=title, case_name=title, court=court, judgment_date=published or None,
            year=_extract_year(published), citation=citation if isinstance(citation, str) else None,
            category=DocumentCategory.ACT if statute else DocumentCategory.JUDGMENT,
            document_type=kind, judgment_text=processed["text"], description=processed["text"][:400],
            acts=json.dumps(processed["entities"]["acts"]), sections=json.dumps(processed["entities"]["sections"]),
            paragraphs=json.dumps(processed["paragraphs"]), embedding=json.dumps(vector),
            **({} if statute else process_judgment(processed["text"])),
        )
        if existing:
            # Preserve ID, original source filename, ownership and related rows.
            for field in ("external_id", "source", "document_url", "title", "case_name",
                          "category", "document_type", "judgment_text", "description", "acts",
                          "sections", "paragraphs", "embedding", "case_facts", "legal_issues",
                          "arguments", "court_reasoning", "final_decision", "acts_sections", "judges"):
                setattr(existing, field, getattr(doc, field))
            for field in ("court", "year", "citation", "judgment_date"):
                if getattr(doc, field):
                    setattr(existing, field, getattr(doc, field))
            # Old generated copies must never be served as the new revision.
            existing.file_type = "JSON"
            existing.pdf_path = existing.file_path = existing.file_hash = None
            existing.summary = existing.extracted_text = None
            doc = existing
        else:
            db.add(doc)
        db.flush()
        result = multilingual_indexing_service.index_document(db, doc)
        db.flush()
        if (result["chunks_failed"] or not (result["chunks_indexed"] or result["chunks_skipped"])
                or multilingual_indexing_service.needs_indexing(db, doc)):
            raise Pause("Incomplete multilingual index. Document rolled back")
        doc.indexing_status = "completed"
        return ("updated" if existing else "inserted"), doc
