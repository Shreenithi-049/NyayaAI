from sqlalchemy.orm import Session
from app.models.legal_document import LegalDocument, DocumentCategory
from app.models.legal_entity import LegalEntity
from app.models.multilingual_index import MultilingualIndex
from app.models.processing_job import ProcessingJob


def official_source():
    """Shared collection includes API ingestion and legacy Indian Kanoon imports only."""
    return (
        ((LegalDocument.source == "indian_kanoon") & LegalDocument.external_id.isnot(None)
         & (LegalDocument.external_id != ""))
        | (LegalDocument.uploaded_by.is_(None) & (
            LegalDocument.source.startswith("https://indiankanoon.org/doc/")
            | LegalDocument.source.startswith("https://www.indiankanoon.org/doc/")
        ))
    )


def official_documents(db: Session):
    return db.query(LegalDocument).filter(official_source())


def get_official_by_id(db: Session, doc_id: int) -> LegalDocument | None:
    return official_documents(db).filter(LegalDocument.id == doc_id).first()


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
    return (
        db.query(LegalDocument.id)
        .filter(LegalDocument.external_id == external_id)
        .scalar()
        is not None
    )


def get_by_external_id(db: Session, external_id: str) -> LegalDocument | None:
    return (
        db.query(LegalDocument)
        .filter(LegalDocument.external_id == external_id)
        .first()
    )
