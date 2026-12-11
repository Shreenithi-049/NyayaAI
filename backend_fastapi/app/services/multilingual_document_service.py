"""Multilingual document upload, metadata correction, and processing service."""

from __future__ import annotations

import json
import os
import re
import shutil
from typing import Any, Optional

from fastapi import BackgroundTasks, HTTPException, UploadFile
from loguru import logger
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.legal_document import DocumentCategory, LegalDocument
from app.models.legal_entity import LegalEntity
from app.models.processing_job import ProcessingJob
from app.models.user import User
from app.repositories import document_repository
from app.services.background_processor import background_processor
from app.services.multilingual_classification_service import (
    multilingual_classification_service,
)
from app.services.multilingual_indexing_service import multilingual_indexing_service
from app.services.multilingual_pdf_processor import compute_file_hash
from app.services.semantic_search_service import semantic_search_service

settings = get_settings()


class MultilingualDocumentService:
    """Handle multilingual document uploads, status queries, reprocessing, and metadata corrections."""

    def upload_with_extraction(
        self,
        db: Session,
        file: UploadFile,
        title: str,
        category: str,
        description: Optional[str],
        citation: Optional[str],
        year: Optional[str],
        court: Optional[str],
        tags: Optional[str],
        enable_ocr: bool,
        admin: User,
        background_tasks: BackgroundTasks,
    ) -> dict[str, Any]:
        """Upload document, check SHA-256 deduplication, and queue Phase 4 processing."""
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF files are allowed")

        try:
            doc_category = DocumentCategory(category.upper())
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid category")

        filename = self._sanitize(file.filename)

        if document_repository.exists_by_source_and_category(db, filename, doc_category):
            raise HTTPException(status_code=409, detail="Document already exists")

        file_path = self._save_file(file, doc_category, filename)

        try:
            file_hash = compute_file_hash(file_path)
        except Exception as exc:
            self._remove_file_quietly(file_path)
            raise HTTPException(status_code=400, detail=f"Failed to read uploaded PDF: {exc}")

        duplicate = document_repository.get_by_file_hash(db, file_hash)
        if duplicate is not None:
            self._remove_file_quietly(file_path)
            raise HTTPException(
                status_code=409,
                detail=f"Duplicate file detected: identical file already exists (document_id={duplicate.id})",
            )

        parsed_year = None
        if year:
            try:
                parsed_year = int(year)
            except ValueError:
                pass

        document = LegalDocument(
            title=title,
            source_file=filename,
            file_path=file_path,
            file_hash=file_hash,
            category=doc_category,
            description=description,
            citation=citation,
            year=parsed_year,
            court=court,
            tags=tags,
            file_type="PDF",
            extracted_text=None,
            extraction_status="pending",
            ner_status="pending",
            classification_status="pending",
            indexing_status="pending",
            uploaded_by=admin.email if admin else "system",
        )

        saved_document = document_repository.create_document(db, document)

        job = background_processor.queue_extraction_job(
            db=db,
            document_id=saved_document.id,
            file_path=file_path,
            background_tasks=background_tasks,
            enable_ocr=enable_ocr,
            file_hash=file_hash,
        )

        return {
            "document_id": saved_document.id,
            "title": saved_document.title,
            "category": saved_document.category.value,
            "file_hash": file_hash,
            "extraction_job_id": job.id,
            "extraction_status": "pending",
        }

    def reprocess_document(
        self,
        db: Session,
        document_id: int,
        enable_ocr: bool,
        background_tasks: BackgroundTasks,
    ) -> Optional[dict[str, Any]]:
        """Re-extract and re-index an existing document cleanly."""
        document = document_repository.get_by_id(db, document_id)
        if not document:
            return None

        source_path = document.file_path or document.pdf_path
        if not source_path or not os.path.isfile(source_path):
            raise HTTPException(status_code=400, detail="Document file not found on server")

        # Prevent duplicate concurrent jobs before mutating status
        job = background_processor.queue_extraction_job(
            db=db,
            document_id=document_id,
            file_path=source_path,
            background_tasks=background_tasks,
            enable_ocr=enable_ocr,
            file_hash=document.file_hash,
            force_reindex=True,
        )

        document.extraction_status = "pending"
        document.ner_status = "pending"
        document.classification_status = "pending"
        document.indexing_status = "pending"
        db.commit()

        return {
            "document_id": document.id,
            "title": document.title,
            "extraction_job_id": job.id,
            "extraction_status": "pending",
        }

    def sync_process_document(
        self,
        db: Session,
        document_id: int,
        file_path: str,
        enable_ocr: bool = True,
        force_reindex: bool = False,
    ) -> dict[str, Any]:
        """Synchronously run the full Phase 4 pipeline for *document_id*."""
        document = document_repository.get_by_id(db, document_id)
        if not document:
            raise ValueError(f"Document {document_id} not found")

        summary = background_processor.run_document_pipeline(
            db=db,
            document=document,
            file_path=file_path,
            enable_ocr=enable_ocr,
            force_reindex=force_reindex,
        )

        db.refresh(document)
        if document.embedding:
            try:
                similar = semantic_search_service.search_similar_documents(
                    db=db,
                    embedding=json.loads(document.embedding),
                    current_document_id=document.id,
                    top_k=5,
                )
                summary["similar_documents"] = similar
            except Exception as exc:
                logger.warning(f"Similar document lookup skipped for doc {document.id}: {exc}")

        return summary

    def get_processing_status(self, db: Session, document_id: int) -> Optional[dict[str, Any]]:
        """Return detailed extraction, NER, classification, indexing, and latest job status."""
        doc = document_repository.get_by_id(db, document_id)
        if not doc:
            return None

        latest_job = (
            db.query(ProcessingJob)
            .filter(ProcessingJob.document_id == document_id)
            .order_by(ProcessingJob.id.desc())
            .first()
        )
        entity_count = db.query(LegalEntity).filter(LegalEntity.document_id == document_id).count()

        ext_meta = None
        if doc.extraction_metadata:
            try:
                ext_meta = json.loads(doc.extraction_metadata)
            except Exception:
                ext_meta = None

        return {
            "document_id": doc.id,
            "title": doc.title,
            "file_hash": doc.file_hash,
            "page_count": doc.page_count,
            "extraction_status": doc.extraction_status,
            "extraction_method": doc.extraction_method,
            "extraction_quality": doc.extraction_quality,
            "detected_language": doc.detected_language,
            "language_confidence": doc.language_confidence,
            "ocr_status": doc.ocr_status,
            "ocr_confidence": doc.ocr_confidence,
            "ner_status": doc.ner_status,
            "entity_count": entity_count,
            "document_type": doc.document_type,
            "classification_status": doc.classification_status,
            "classification_confidence": doc.classification_confidence,
            "classification_method": doc.classification_method,
            "indexing_status": doc.indexing_status,
            "multilingual_indexed": multilingual_indexing_service.is_indexed(db, doc.id),
            "processed_at": doc.processed_at.isoformat() if doc.processed_at else None,
            "extraction_summary": ext_meta,
            "latest_job": background_processor.get_job_status(db, latest_job.id) if latest_job else None,
        }

    def get_document_entities(
        self,
        db: Session,
        document_id: int,
        entity_type: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        doc = document_repository.get_by_id(db, document_id)
        if not doc:
            return None

        query = db.query(LegalEntity).filter(LegalEntity.document_id == document_id)
        if entity_type:
            query = query.filter(LegalEntity.entity_type == entity_type.upper())
        rows = query.order_by(LegalEntity.page_number, LegalEntity.start_offset).all()

        return {
            "document_id": doc.id,
            "ner_status": doc.ner_status,
            "total_entities": len(rows),
            "entities": [r.to_dict() for r in rows],
        }

    def get_document_metadata(self, db: Session, document_id: int) -> Optional[dict[str, Any]]:
        doc = document_repository.get_by_id(db, document_id)
        if not doc:
            return None

        envelope = None
        if doc.metadata_json:
            try:
                envelope = json.loads(doc.metadata_json)
            except Exception:
                envelope = None

        indicators = []
        if doc.classification_indicators:
            try:
                indicators = json.loads(doc.classification_indicators)
            except Exception:
                indicators = []

        return {
            "document_id": doc.id,
            "title": doc.title,
            "category": doc.category.value if doc.category else None,
            "document_type": doc.document_type,
            "classification_confidence": doc.classification_confidence,
            "classification_method": doc.classification_method,
            "classification_status": doc.classification_status,
            "classification_indicators": indicators,
            "detected_language": doc.detected_language,
            "court": doc.court,
            "citation": doc.citation,
            "year": doc.year,
            "judges": doc.judges,
            "judgment_date": doc.judgment_date,
            "acts": doc.acts,
            "sections": doc.sections,
            "metadata_envelope": envelope,
        }

    def correct_metadata(
        self,
        db: Session,
        document_id: int,
        corrections: dict[str, Any],
        actor: User,
    ) -> Optional[dict[str, Any]]:
        """
        Apply authorized metadata or extracted_text corrections with audit trail,
        preserving original extracted values and triggering safe re-indexing when needed.
        """
        doc = document_repository.get_by_id(db, document_id)
        if not doc:
            return None

        existing_env = None
        if doc.metadata_json:
            try:
                existing_env = json.loads(doc.metadata_json)
            except Exception:
                existing_env = None

        audit_fields: dict[str, Any] = {}
        reindexed_needed = False

        if "title" in corrections and corrections["title"] is not None:
            doc.title = corrections["title"].strip()
            audit_fields["document_title"] = doc.title
        if "court" in corrections and corrections["court"] is not None:
            doc.court = corrections["court"].strip()
            audit_fields["court_name"] = doc.court
        if "citation" in corrections and corrections["citation"] is not None:
            doc.citation = corrections["citation"].strip()
            audit_fields["citation"] = doc.citation
        if "year" in corrections and corrections["year"] is not None:
            doc.year = corrections["year"]
            audit_fields["year"] = doc.year
        if "judges" in corrections and corrections["judges"] is not None:
            doc.judges = corrections["judges"].strip()
            audit_fields["judges"] = doc.judges
        if "judgment_date" in corrections and corrections["judgment_date"] is not None:
            doc.judgment_date = corrections["judgment_date"].strip()
            audit_fields["judgment_date"] = doc.judgment_date
        if "document_type" in corrections and corrections["document_type"] is not None:
            doc.document_type = corrections["document_type"].strip().lower()
            doc.classification_status = "verified"
            audit_fields["document_type"] = doc.document_type
        if "extracted_text" in corrections and corrections["extracted_text"] is not None:
            doc.extracted_text = corrections["extracted_text"]
            doc.summary = background_processor._generate_summary(doc.extracted_text)
            audit_fields["extracted_text_updated"] = True
            reindexed_needed = True

        new_env = multilingual_classification_service.apply_metadata_correction(
            existing_env,
            audit_fields,
            actor_email=actor.email if actor else "unknown",
        )
        doc.metadata_json = json.dumps(new_env, ensure_ascii=False)
        db.commit()
        db.refresh(doc)

        if reindexed_needed:
            res = multilingual_indexing_service.ensure_indexed(db, doc, force=False)
            if res is not None and res.get("chunks_failed", 0) > 0:
                doc.indexing_status = "failed"
            elif multilingual_indexing_service.is_indexed(db, doc.id):
                doc.indexing_status = "completed"
            db.commit()

        return self.get_document_metadata(db, document_id)

    def verify_entity(
        self,
        db: Session,
        document_id: int,
        entity_id: int,
        verification_status: str,
        corrected_text: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        row = (
            db.query(LegalEntity)
            .filter(LegalEntity.id == entity_id, LegalEntity.document_id == document_id)
            .first()
        )
        if not row:
            return None
        row.verification_status = verification_status
        row.is_uncertain = verification_status == "uncertain"
        if corrected_text is not None and corrected_text.strip():
            row.entity_text = corrected_text.strip()
        db.commit()
        db.refresh(row)
        return row.to_dict()

    def _sanitize(self, filename: str) -> str:
        return re.sub(r"[^a-zA-Z0-9._\-]", "_", filename)

    def _save_file(
        self,
        file: UploadFile,
        category: DocumentCategory,
        filename: str,
    ) -> str:
        folder = os.path.join(settings.UPLOAD_DIR, category.value.lower())
        os.makedirs(folder, exist_ok=True)
        destination = os.path.join(folder, filename)
        with open(destination, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return destination

    @staticmethod
    def _remove_file_quietly(path: str) -> None:
        try:
            if path and os.path.isfile(path):
                os.remove(path)
        except Exception:
            pass


multilingual_document_service = MultilingualDocumentService()
