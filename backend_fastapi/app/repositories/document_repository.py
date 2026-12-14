import hashlib
import re
import unicodedata

from sqlalchemy import case, func, select, text
from sqlalchemy.orm import Session
from app.models.legal_document import LegalDocument, DocumentCategory
from app.models.legal_entity import LegalEntity
from app.models.multilingual_index import MultilingualIndex
from app.models.processing_job import ProcessingJob


def raw_official_source():
    """Shared collection includes API ingestion and legacy Indian Kanoon imports only."""
    return (
        ((LegalDocument.source == "indian_kanoon") & LegalDocument.external_id.isnot(None)
         & (LegalDocument.external_id != "")
         & (LegalDocument.uploaded_by.is_(None) | (LegalDocument.uploaded_by == "indian_kanoon")))
        | (LegalDocument.uploaded_by.is_(None) & (
            LegalDocument.source.startswith("https://indiankanoon.org/doc/")
            | LegalDocument.source.startswith("https://www.indiankanoon.org/doc/")
        ))
    )


def normalize_tid(value):
    value = str(value or "").strip()
    if re.fullmatch(r"[0-9]+", value):
        return value.lstrip("0") or None
    return None


def provider_id(doc):
    if doc.uploaded_by not in (None, "indian_kanoon"):
        return None
    if doc.source == "indian_kanoon":
        return normalize_tid(doc.external_id)
    if doc.uploaded_by is None:
        match = re.fullmatch(r"https://(?:www\.)?indiankanoon\.org/doc/([0-9]+)/?", doc.source or "")
        if match:
            return normalize_tid(match[1])
    return None


def content_hash(body):
    """Hash text separately from the PDF file hash and per-chunk hashes."""
    normalized = " ".join(unicodedata.normalize("NFC", body or "").split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest() if normalized else None


def _identity():
    source = LegalDocument.source
    legacy = func.rtrim(func.replace(func.replace(source, "https://indiankanoon.org/doc/", ""),
                                     "https://www.indiankanoon.org/doc/", ""), "/")
    value = case((source == "indian_kanoon", LegalDocument.external_id), else_=legacy)
    return func.ltrim(func.trim(value), "0")


def open_source():
    doc = LegalDocument
    def dataset(court):
        return ((doc.source == "dattam_" + court)
                & doc.source_file.regexp_match(r"^open_" + court + r"_[a-f0-9]{64}\.pdf$")
                & doc.document_url.regexp_match(
                    r"^https://indian-" + court +
                    r"-court-judgments\.s3\.ap-south-1\.amazonaws\.com/data/pdf/year=[0-9]{4}/[^?#]+\.pdf$"))
    return (doc.uploaded_by.is_(None) & doc.external_id.is_(None)
            & (dataset("supreme") | dataset("high")))


def valid_source():
    return open_source() | (raw_official_source() & _identity().regexp_match(r"^[1-9][0-9]*$"))


def _preference():
    return (func.nullif(LegalDocument.judgment_text, "").isnot(None).desc(),
            func.nullif(LegalDocument.extracted_text, "").isnot(None).desc(),
            LegalDocument.external_id.isnot(None).desc(),
            LegalDocument.multilingual_embedding.isnot(None).desc(), LegalDocument.id)


def official_source():
    """One search/list representative per provider ID. Never rewrite foreign keys."""
    ranked = select(
        LegalDocument.id.label("row_id"),
        func.row_number().over(partition_by=case((open_source(), LegalDocument.source_file), else_=_identity()), order_by=_preference()).label("position")
    ).where(valid_source()).correlate(None).subquery()
    return LegalDocument.id.in_(select(ranked.c.row_id).where(ranked.c.position == 1))


def lock_provider_write(db, tid):
    # Serialize the final lookup and insert in the same transaction, including
    # across API and acquisition processes. This does not change a document.
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        db.execute(text("UPDATE legal_documents SET id=id WHERE 0"))
    elif dialect == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": "ik:" + tid})


def searchable_source():
    """Only published official records with an active BGE-M3 index."""
    from app.services.multilingual_embedding_service import multilingual_embedding_service as model
    ready = select(MultilingualIndex.id).where(
        MultilingualIndex.document_id == LegalDocument.id,
        MultilingualIndex.chunk_index == 0,
        MultilingualIndex.model_name == model.model_name,
        MultilingualIndex.embedding_dim == model.expected_dim,
    ).correlate(LegalDocument).exists()
    return (official_source() & (LegalDocument.indexing_status == "completed")
            & LegalDocument.multilingual_embedding.isnot(None) & ready)


def official_documents(db: Session):
    return db.query(LegalDocument).filter(official_source())


def get_official_by_id(db: Session, doc_id: int) -> LegalDocument | None:
    return db.query(LegalDocument).filter(valid_source(), LegalDocument.id == doc_id).first()


def get_all(db: Session) -> list[LegalDocument]:
    return official_documents(db).all()


def get_by_id(db: Session, doc_id: int) -> LegalDocument | None:
    return db.query(LegalDocument).filter(LegalDocument.id == doc_id).first()


def get_by_category(db: Session, category: DocumentCategory) -> list[LegalDocument]:
    return official_documents(db).filter(LegalDocument.category == category).all()


def count(db: Session) -> int:
    return official_documents(db).count()


def exists_by_source_and_category(db: Session, source_file: str, category: DocumentCategory) -> bool:
    return (
        db.query(LegalDocument.id)
        .filter(LegalDocument.source_file == source_file, LegalDocument.category == category)
        .scalar()
        is not None
    )


def create_document(db: Session, doc: LegalDocument) -> LegalDocument:
    tid = provider_id(doc)
    if doc.source == "indian_kanoon" and not tid:
        raise ValueError("Invalid provider ID")
    if tid:
        lock_provider_write(db, tid)
        existing = get_by_external_id(db, tid)
        if existing:
            db.commit()
            return existing
        if doc.source == "indian_kanoon":
            doc.external_id = tid
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def delete_document(db: Session, doc: LegalDocument) -> None:
    try:
        db.query(MultilingualIndex).filter(
            MultilingualIndex.document_id == doc.id
        ).delete(synchronize_session=False)
        db.query(LegalEntity).filter(
            LegalEntity.document_id == doc.id
        ).delete(synchronize_session=False)
        db.query(ProcessingJob).filter(
            ProcessingJob.document_id == doc.id
        ).delete(synchronize_session=False)
        db.delete(doc)
        db.commit()
    except Exception:
        db.rollback()
        raise


def get_by_file_hash(db: Session, file_hash: str) -> LegalDocument | None:
    if not file_hash:
        return None
    return (
        db.query(LegalDocument)
        .filter(LegalDocument.file_hash == file_hash)
        .first()
    )


def exists_by_external_id(db: Session, external_id: str) -> bool:
    return get_by_external_id(db, external_id) is not None


def get_by_external_id(db: Session, external_id: str) -> LegalDocument | None:
    tid = normalize_tid(external_id)
    if not tid:
        return None
    return (db.query(LegalDocument).filter(raw_official_source(), _identity() == tid)
            .order_by(*_preference()).first())
