"""Read-only source material for the multilingual reader."""

from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.middleware.auth import get_current_user
from app.models.legal_document import LegalDocument
from app.models.legal_entity import LegalEntity
from app.models.user import Role, User
from app.services.legal_translation import reference_terms
from app.services.legal_document_presentation import document_text

router = APIRouter(prefix="/documents", tags=["Document Reader"])


def _can_read(doc: LegalDocument, user: User) -> bool:
    owner = (doc.uploaded_by or "").strip().casefold()
    if user.role == Role.ADMIN or owner == user.email.casefold():
        return True
    if owner == "indian_kanoon" and doc.source == "indian_kanoon":
        return True
    if owner:
        return False
    try:
        source = urlsplit(doc.source or "")
    except ValueError:
        return False
    return (
        doc.file_type == "JSON"
        or (source.scheme == "https" and source.hostname in {"indiankanoon.org", "www.indiankanoon.org"})
    )


@router.get("/{document_id}/reader")
def read_document(
    document_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.get(LegalDocument, document_id)
    if doc is None or not _can_read(doc, user):
        raise HTTPException(status_code=404, detail="Document unavailable.")

    text, text_kind = document_text(doc)
    entities = db.query(LegalEntity.entity_text).filter(
        LegalEntity.document_id == doc.id,
        LegalEntity.entity_type.in_(("JUDGE", "PETITIONER", "RESPONDENT", "PARTY", "CASE_NUMBER", "CITATION")),
        LegalEntity.is_uncertain.is_(False),
    ).order_by(LegalEntity.id).limit(60).all()
    metadata = [doc.title, doc.case_name, doc.court, doc.citation, doc.judges, doc.external_id, doc.document_url]
    terms = list(dict.fromkeys(term.strip() for term in [*metadata, *(row[0] for row in entities)]
                               if term and 0 < len(term.strip()) <= 300))[:40]
    pdf = doc.pdf_path or doc.file_path
    return {
        "id": doc.id,
        "title": doc.title,
        "court": doc.court,
        "citation": doc.citation,
        "year": doc.year,
        "source_url": doc.document_url,
        "text": text,
        "reference_terms": reference_terms(text),
        "text_kind": text_kind,
        "has_pdf": bool(pdf and Path(pdf).suffix.lower() == ".pdf" and Path(pdf).is_file()),
        "protected_terms": terms,
    }
