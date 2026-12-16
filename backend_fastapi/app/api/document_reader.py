"""Read-only source material for the multilingual reader."""

import re
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.middleware.auth import get_current_user
from app.models.legal_document import LegalDocument
from app.models.legal_entity import LegalEntity
from app.models.user import Role, User
from app.repositories.document_repository import get_by_external_id, provider_id
from app.services.legal_plaintext import plain
from app.services.legal_translation import reference_terms
from app.services.legal_document_presentation import document_text

router = APIRouter(prefix="/documents", tags=["Document Reader"])


def _can_read(doc: LegalDocument, user: User) -> bool:
    owner = (doc.uploaded_by or "").strip().casefold()
    if user.role == Role.ADMIN or owner == user.email.casefold():
        return True
    if owner in {"", "indian_kanoon"} and doc.source == "indian_kanoon" and (owner or provider_id(doc)):
        return True
    if owner:
        return False
    try:
        source = urlsplit(doc.source or "")
    except ValueError:
        return False
    return (
        doc.file_type == "JSON"
        or (doc.source in {"dattam_high", "dattam_supreme"} and doc.uploaded_by is None)
        or (source.scheme == "https" and source.hostname in {"indiankanoon.org", "www.indiankanoon.org"})
    )


def _body(doc):
    text, kind = document_text(doc)
    if provider_id(doc):
        text = plain(text)
        if (doc.extraction_status in {"failed", "partial"} or doc.extraction_quality in {"poor", "failed"}
                or text == plain(doc.description) or text.endswith(("...", "…"))):
            kind = "excerpt"
    return text, kind


def _matches(stored, remote, tid):
    if not remote or provider_id(remote) != tid or not remote.title or not remote.judgment_text:
        return False
    if not stored:
        return True
    if stored.year and remote.year and str(stored.year) != str(remote.year):
        return False
    def terms(doc):
        return set(re.findall(r"[^\W\d_]{3,}", plain(doc.title or "").casefold())) - {
            "and", "the", "versus", "state", "others", "anr", "ors", "india", "union"}
    before, after = terms(stored), terms(remote)
    return (not before or len(before & after) >= min(2, len(before))) and (
        plain(remote.judgment_text) != plain(stored.description))


def resolve_document(document_id, db, user):
    """Authorize local IDs before even consulting the public provider cache."""
    key = str(document_id)
    requested = re.fullmatch(r"ik-([1-9][0-9]{0,18})", key)
    if requested:
        tid = requested[1]
        doc = get_by_external_id(db, tid) if isinstance(db, Session) else None
    else:
        doc = db.get(LegalDocument, int(key)) if re.fullmatch(r"[0-9]{1,18}", key) else None
        tid = provider_id(doc) if doc else None
    if (doc is None and not requested) or (doc is not None and not _can_read(doc, user)):
        raise HTTPException(404, "Document unavailable.")
    if doc is not None:
        text, kind = _body(doc)
        if kind == "document" or not tid:
            return doc, text, kind, False, None
        if not requested:
            other = get_by_external_id(db, tid)
            if other and other.id != doc.id and _can_read(other, user) and provider_id(other) == tid:
                body, scope = _body(other)
                if scope == "document":
                    return other, body, scope, False, None
    from app.services.hybrid_search import full_document, SourceUnavailable
    try:
        live = full_document(tid)
        if not _matches(doc, live, tid):
            raise SourceUnavailable("sourceUnavailable")
        body = plain(live.judgment_text)
        if not body or body.endswith(("...", "…")) or (doc and len(body) <= len(text) and body in text):
            raise SourceUnavailable("sourceUnavailable")
        if doc:
            for field in ("court", "judges", "citation", "year", "judgment_date"):
                if not getattr(live, field):
                    setattr(live, field, getattr(doc, field))
        return live, body, "document", True, None
    except SourceUnavailable as error:
        reason = str(error) if str(error) in {"budgetReached", "liveDisabled"} else "sourceUnavailable"
        if not doc:
            raise HTTPException(503, reason) from None
        return doc, text, "excerpt", False, reason


@router.get("/{document_id}/reader")
def read_document(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc, text, text_kind, external, warning = resolve_document(document_id, db, user)
    tid = provider_id(doc)
    entities = [] if external else db.query(LegalEntity.entity_text).filter(
        LegalEntity.document_id == doc.id,
        LegalEntity.entity_type.in_(("JUDGE", "PETITIONER", "RESPONDENT", "PARTY", "CASE_NUMBER", "CITATION")),
        LegalEntity.is_uncertain.is_(False),
    ).order_by(LegalEntity.id).limit(60).all()
    metadata = [doc.title, doc.case_name, doc.court, doc.citation, doc.judges, doc.external_id, doc.document_url]
    terms = list(dict.fromkeys(plain(term, inline=True) for term in [*metadata, *(row[0] for row in entities)]
                               if term and 0 < len(term.strip()) <= 300))[:40]
    case_number = re.search(r"(?im)\b(?:writ petition|civil appeal|criminal appeal|case|appeal|petition)\s*(?:\([a-z.]+\)\s*)?no\.?\s*\d[\d/-]*(?:\s+of\s+\d{4})?", text[:6000])
    pdf = doc.pdf_path or doc.file_path
    return {
        "id": doc.id,
        "title": plain(doc.title, inline=True),
        "case_number": case_number[0] if case_number else None,
        "judges": plain(doc.judges, inline=True),
        "warning": warning,
        "court": plain(doc.court, inline=True),
        "citation": plain(doc.citation, inline=True),
        "year": doc.year,
        "date": doc.judgment_date,
        "provider": "indian_kanoon" if tid else None,
        "category": doc.category.value if doc.category else "JUDGMENT",
        "source_url": doc.document_url or (doc.source if tid else None),
        "text": text,
        "reference_terms": reference_terms(text),
        "text_kind": text_kind,
        "generated_pdf": external,
        "has_pdf": external or bool(pdf and Path(pdf).suffix.lower() == ".pdf" and Path(pdf).is_file()),
        "protected_terms": terms,
    }
