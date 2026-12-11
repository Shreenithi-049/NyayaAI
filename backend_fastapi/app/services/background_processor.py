"""Background document processor with retry support and Phase 4 unified pipeline.

Uses FastAPI BackgroundTasks with database-backed ProcessingJob tracking,
per-document locking, SHA-256 tracking, abandoned-job recovery, and
independent status tracking across extraction, NER, classification, and
Phase 3 multilingual indexing.
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import BackgroundTasks
from loguru import logger
from sqlalchemy.orm import Session

from app.models.legal_document import LegalDocument
from app.models.processing_job import JobStatus, JobType, ProcessingJob
from app.services.embedding_service import EmbeddingService
from app.services.multilingual_classification_service import (
    multilingual_classification_service,
)
from app.services.multilingual_indexing_service import multilingual_indexing_service
from app.services.multilingual_ner_service import multilingual_ner_service
from app.services.multilingual_pdf_processor import (
    ProcessingStatus,
    compute_file_hash,
    multilingual_pdf_processor,
)

_locks_guard = threading.Lock()
_doc_process_locks: dict[int, threading.Lock] = {}
_english_embedding_service: Optional[EmbeddingService] = None


def _get_doc_process_lock(doc_id: int) -> threading.Lock:
    with _locks_guard:
        lock = _doc_process_locks.get(doc_id)
        if lock is None:
            lock = threading.Lock()
            _doc_process_locks[doc_id] = lock
        return lock


def _get_english_embedding_service() -> EmbeddingService:
    global _english_embedding_service
    if _english_embedding_service is None:
        _english_embedding_service = EmbeddingService()
    return _english_embedding_service


class BackgroundProcessor:
    """Manage background document processing with persistent job tracking."""

    DEFAULT_MAX_ATTEMPTS = 3

    def queue_extraction_job(
        self,
        db: Session,
        document_id: int,
        file_path: str,
        background_tasks: Optional[BackgroundTasks] = None,
        enable_ocr: bool = True,
        file_hash: Optional[str] = None,
        force_reindex: bool = False,
    ) -> ProcessingJob:
        """Create and queue a document processing job, preventing duplicate concurrent jobs."""
        existing = (
            db.query(ProcessingJob)
            .filter(
                ProcessingJob.document_id == document_id,
                ProcessingJob.status.in_([JobStatus.PENDING, JobStatus.PROCESSING]),
            )
            .order_by(ProcessingJob.id.desc())
            .first()
        )
        if existing:
            logger.info(
                f"Active job {existing.id} already exists for document {document_id} "
                f"(status={existing.status.value}) — skipping duplicate job"
            )
            return existing

        resolved_hash = file_hash
        if not resolved_hash and file_path and os.path.isfile(file_path):
            try:
                resolved_hash = compute_file_hash(file_path)
            except Exception:
                resolved_hash = None

        job = ProcessingJob(
            job_type=JobType.DOCUMENT_PROCESSING,
            status=JobStatus.PENDING,
            document_id=document_id,
            file_path=file_path,
            file_hash=resolved_hash,
            attempts=0,
            max_attempts=self.DEFAULT_MAX_ATTEMPTS,
            current_stage="queued",
            job_metadata={"enable_ocr": enable_ocr, "force_reindex": force_reindex},
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        if background_tasks is not None:
            background_tasks.add_task(
                self._process_extraction_job,
                job_id=job.id,
                document_id=document_id,
                file_path=file_path,
                enable_ocr=enable_ocr,
                force_reindex=force_reindex,
            )

        logger.info(f"Queued processing job {job.id} for document {document_id}")
        return job

    def _process_extraction_job(
        self,
        job_id: int,
        document_id: int,
        file_path: str,
        enable_ocr: bool = True,
        force_reindex: bool = False,
    ):
        """Execute the full Phase 4 processing job in a dedicated DB session."""
        from app.core.database import SessionLocal

        db = SessionLocal()
        job: Optional[ProcessingJob] = None
        document: Optional[LegalDocument] = None
        try:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job:
                logger.error(f"Job {job_id} not found")
                return

            if job.status == JobStatus.COMPLETED:
                logger.info(f"Job {job_id} already completed — skipping idempotently")
                return

            if (job.attempts or 0) >= (job.max_attempts or self.DEFAULT_MAX_ATTEMPTS):
                self._fail_job(
                    db,
                    job,
                    f"Maximum retry attempts ({job.max_attempts or self.DEFAULT_MAX_ATTEMPTS}) reached",
                )
                return

            document = db.query(LegalDocument).filter(LegalDocument.id == document_id).first()
            if not document:
                self._fail_job(db, job, f"Document {document_id} not found")
                return

            job.status = JobStatus.PROCESSING
            job.started_at = datetime.now(timezone.utc)
            job.attempts = (job.attempts or 0) + 1
            job.current_stage = "extraction"
            db.commit()

            document.extraction_status = "processing"
            db.commit()

            self.run_document_pipeline(
                db=db,
                document=document,
                file_path=file_path,
                enable_ocr=enable_ocr,
                force_reindex=force_reindex,
                job=job,
            )

        except Exception as exc:
            logger.exception(f"Processing job {job_id} failed: {exc}")
            try:
                db.rollback()
            except Exception:
                pass
            if job is not None:
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if job is not None:
                    self._fail_job(db, job, str(exc))
            if document is not None:
                document = db.query(LegalDocument).filter(LegalDocument.id == document_id).first()
                if document is not None and document.extraction_status in (None, "pending", "processing"):
                    document.extraction_status = "failed"
                    db.commit()
        finally:
            db.close()

    def run_document_pipeline(
        self,
        db: Session,
        document: LegalDocument,
        file_path: str,
        enable_ocr: bool = True,
        force_reindex: bool = False,
        job: Optional[ProcessingJob] = None,
    ) -> dict:
        """
        Execute unified Phase 4 workflow for *document*:
          1. File hash & PDF text / OCR extraction
          2. Quality validation & language detection
          3. Multilingual legal NER (failure-isolated)
          4. Document classification & metadata extraction (failure-isolated)
          5. English MiniLM preservation (never overwrites existing)
          6. Phase 3 multilingual indexing (independent status)
        """
        lock = _get_doc_process_lock(document.id)
        with lock:
            t0 = time.time()

            if not document.file_hash and file_path and os.path.isfile(file_path):
                try:
                    document.file_hash = compute_file_hash(file_path)
                except Exception:
                    pass

            # ── Stage 1 & 2: Extraction + Quality + Language ─────────────
            result = multilingual_pdf_processor.extract_text(
                file_path=file_path,
                enable_ocr=enable_ocr,
            )

            document.extraction_method = self._determine_extraction_method(result.extraction_methods)
            document.detected_language = result.primary_language.value
            document.language_confidence = result.average_confidence
            document.extraction_status = result.status.value
            document.extraction_quality = result.quality_level
            document.ocr_status = result.ocr_status
            document.ocr_confidence = result.ocr_confidence
            document.page_count = result.total_pages
            document.extraction_metadata = json.dumps(result.to_dict(), ensure_ascii=False)

            if result.combined_text and result.combined_text.strip():
                document.extracted_text = result.combined_text
                if not document.summary:
                    document.summary = self._generate_summary(result.combined_text)

            # Do NOT run NER/classification/indexing if extraction completely failed
            if result.status == ProcessingStatus.FAILED or not (result.combined_text or "").strip():
                document.ner_status = "skipped"
                document.classification_status = "skipped"
                document.indexing_status = "skipped"
                document.processed_at = datetime.now(timezone.utc)
                db.commit()

                err_summary = "; ".join(result.errors) if result.errors else "Extraction produced no text"
                if job is not None:
                    job.detected_language = result.primary_language.value
                    job.extraction_method = document.extraction_method
                    job.confidence_score = result.average_confidence
                    job.processing_time_seconds = time.time() - t0
                    job.result_summary = json.dumps({
                        "extraction_status": result.status.value,
                        "quality_level": result.quality_level,
                        "total_pages": result.total_pages,
                        "pages_with_text": result.pages_with_text,
                        "errors": result.errors[:5],
                    })
                    self._fail_job(db, job, err_summary)

                return {
                    "document_id": document.id,
                    "extraction_status": document.extraction_status,
                    "extraction_quality": document.extraction_quality,
                    "ner_status": document.ner_status,
                    "classification_status": document.classification_status,
                    "indexing_status": document.indexing_status,
                    "errors": result.errors,
                }

            # ── Stage 3: Multilingual Legal NER (savepoint-isolated) ─────
            entities = []
            if job is not None:
                job.current_stage = "ner"
                db.flush()
            try:
                entities = multilingual_ner_service.extract_entities(
                    result.combined_text,
                    default_language=result.primary_language.value,
                )
                with db.begin_nested():
                    multilingual_ner_service.persist_entities(
                        db=db,
                        document_id=document.id,
                        entities=entities,
                        replace_existing=True,
                    )
                document.ner_status = "completed"
            except Exception as ner_exc:
                logger.error(f"NER failed for doc {document.id} (preserving extraction): {ner_exc}")
                document.ner_status = "failed"
                entities = []

            # ── Stage 4: Classification & Metadata (savepoint-isolated) ──
            if job is not None:
                job.current_stage = "classification"
                db.flush()
            try:
                cls_res = multilingual_classification_service.classify(
                    title=document.title,
                    text=result.combined_text,
                    entities=entities,
                )
                extracted_meta = multilingual_classification_service.extract_metadata(
                    title=document.title,
                    text=result.combined_text,
                    source_language=result.primary_language.value,
                    classification=cls_res,
                    entities=entities,
                )

                document.document_type = cls_res.document_type.value
                document.classification_confidence = cls_res.confidence
                document.classification_method = cls_res.classification_method
                document.classification_status = cls_res.classification_status
                document.classification_indicators = json.dumps(cls_res.indicators, ensure_ascii=False)

                # Populate missing document columns only if not already set
                if not document.court and extracted_meta.get("court_name"):
                    document.court = extracted_meta["court_name"]
                if not document.judges and extracted_meta.get("judge_names"):
                    document.judges = "; ".join(extracted_meta["judge_names"])
                if not document.judgment_date and extracted_meta.get("judgment_date"):
                    document.judgment_date = extracted_meta["judgment_date"]
                if not document.citation and extracted_meta.get("citations"):
                    document.citation = extracted_meta["citations"][0]
                if not document.acts and extracted_meta.get("acts"):
                    document.acts = json.dumps(extracted_meta["acts"], ensure_ascii=False)
                if not document.sections and extracted_meta.get("sections"):
                    document.sections = json.dumps(extracted_meta["sections"], ensure_ascii=False)
                if not document.acts_sections:
                    combined_as = extracted_meta.get("acts", []) + extracted_meta.get("sections", [])
                    if combined_as:
                        document.acts_sections = ", ".join(combined_as[:40])

                # Preserve any user corrections if metadata_json already existed
                existing_env = None
                if document.metadata_json:
                    try:
                        existing_env = json.loads(document.metadata_json)
                    except Exception:
                        existing_env = None

                if isinstance(existing_env, dict) and existing_env.get("corrected"):
                    new_env = {
                        "extracted": extracted_meta,
                        "corrected": existing_env["corrected"],
                        "effective": {**extracted_meta, **existing_env["corrected"]},
                        "audit_trail": existing_env.get("audit_trail", []),
                    }
                else:
                    new_env = multilingual_classification_service.build_metadata_audit_envelope(extracted_meta)

                document.metadata_json = json.dumps(new_env, ensure_ascii=False)
            except Exception as cls_exc:
                logger.error(f"Classification/metadata failed for doc {document.id}: {cls_exc}")
                document.classification_status = "failed"

            # ── Stage 5: Preserve English MiniLM embedding (only when absent) ──
            if (
                not document.embedding
                and result.combined_text
                and result.primary_language.value in ("en", "mixed")
            ):
                try:
                    emb = _get_english_embedding_service().embed(result.combined_text[:8000])
                    if emb:
                        document.embedding = json.dumps(emb)
                except Exception as emb_exc:
                    logger.warning(f"MiniLM embedding skipped for doc {document.id}: {emb_exc}")

            db.commit()
            db.refresh(document)

            # ── Stage 6: Phase 3 Multilingual BGE-M3 Indexing ──────────
            if job is not None:
                job.current_stage = "indexing"
                db.commit()

            try:
                ml_res = multilingual_indexing_service.ensure_indexed(
                    db,
                    document,
                    force=force_reindex,
                )
                if ml_res is not None and ml_res.get("chunks_failed", 0) > 0:
                    document.indexing_status = "failed"
                elif multilingual_indexing_service.is_indexed(db, document.id):
                    document.indexing_status = "completed"
                else:
                    document.indexing_status = "failed"
            except Exception as idx_exc:
                logger.error(f"Multilingual indexing failed for doc {document.id}: {idx_exc}")
                document.indexing_status = "failed"

            document.processed_at = datetime.now(timezone.utc)
            db.commit()

            # ── Complete Job ─────────────────────────────────────────────
            elapsed = time.time() - t0
            if job is not None:
                job.status = JobStatus.COMPLETED
                job.current_stage = "completed"
                job.completed_at = datetime.now(timezone.utc)
                job.processing_time_seconds = elapsed
                job.detected_language = document.detected_language
                job.extraction_method = document.extraction_method
                job.confidence_score = result.average_confidence
                job.last_error = "; ".join(result.errors[:3]) if result.errors else None
                job.result_summary = json.dumps({
                    "total_pages": result.total_pages,
                    "pages_with_text": result.pages_with_text,
                    "total_word_count": result.total_word_count,
                    "extraction_status": document.extraction_status,
                    "extraction_quality": document.extraction_quality,
                    "ocr_status": document.ocr_status,
                    "ner_status": document.ner_status,
                    "entity_count": len(entities),
                    "document_type": document.document_type,
                    "classification_status": document.classification_status,
                    "indexing_status": document.indexing_status,
                    "errors": result.errors[:5],
                })
                db.commit()

            logger.info(
                f"Pipeline complete doc_id={document.id}: ext={document.extraction_status} "
                f"lang={document.detected_language} ner={document.ner_status} "
                f"cls={document.document_type}({document.classification_status}) "
                f"idx={document.indexing_status}"
            )

            return {
                "document_id": document.id,
                "extraction_status": document.extraction_status,
                "extraction_quality": document.extraction_quality,
                "detected_language": document.detected_language,
                "ocr_status": document.ocr_status,
                "ner_status": document.ner_status,
                "entity_count": len(entities),
                "document_type": document.document_type,
                "classification_status": document.classification_status,
                "indexing_status": document.indexing_status,
                "word_count": result.total_word_count,
            }

    def _fail_job(self, db: Session, job: ProcessingJob, error: str):
        """Mark job as failed."""
        job.status = JobStatus.FAILED
        job.current_stage = "failed"
        job.completed_at = datetime.now(timezone.utc)
        job.last_error = error[:500] if len(error) > 500 else error
        db.commit()

    def _determine_extraction_method(self, methods: dict) -> str:
        """Determine overall extraction method from page-level methods."""
        if not methods:
            return "none"

        has_digital = methods.get("digital", 0) > 0
        has_ocr = methods.get("ocr", 0) > 0

        if has_digital and has_ocr:
            return "mixed"
        if has_ocr:
            return "ocr"
        if has_digital:
            return "digital"
        return "none"

    @staticmethod
    def _generate_summary(text: str) -> str:
        if not text or len(text.strip()) < 50:
            return ""
        sentences = text.split(".")
        summary = ". ".join(sentences[:5])
        return summary[:500] + "..." if len(summary) > 500 else summary

    def get_job_status(self, db: Session, job_id: int) -> Optional[dict]:
        """Get status of a processing job."""
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if not job:
            return None

        summary = None
        if job.result_summary:
            try:
                summary = json.loads(job.result_summary)
            except Exception:
                summary = job.result_summary

        return {
            "id": job.id,
            "type": job.job_type.value,
            "status": job.status.value,
            "current_stage": job.current_stage,
            "document_id": job.document_id,
            "file_hash": job.file_hash,
            "attempts": job.attempts,
            "max_attempts": job.max_attempts,
            "last_error": job.last_error,
            "detected_language": job.detected_language,
            "extraction_method": job.extraction_method,
            "confidence_score": job.confidence_score,
            "processing_time_seconds": job.processing_time_seconds,
            "result_summary": summary,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        }

    def retry_job(self, db: Session, job_id: int, run_sync: bool = True) -> Optional[ProcessingJob]:
        """Retry a specific failed job if under max_attempts."""
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if not job:
            return None
        if job.status == JobStatus.COMPLETED:
            return job
        if (job.attempts or 0) >= (job.max_attempts or self.DEFAULT_MAX_ATTEMPTS):
            return job
        if not job.file_path or not job.document_id:
            return job

        job.status = JobStatus.PENDING
        job.current_stage = "retry_queued"
        db.commit()

        if run_sync:
            meta = job.job_metadata or {}
            self._process_extraction_job(
                job_id=job.id,
                document_id=job.document_id,
                file_path=job.file_path,
                enable_ocr=meta.get("enable_ocr", True),
                force_reindex=meta.get("force_reindex", False),
            )
            db.refresh(job)
        return job

    def retry_failed_jobs(self, db: Session, max_age_hours: int = 24) -> int:
        """Retry failed jobs that haven't exceeded max attempts."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)

        failed_jobs = (
            db.query(ProcessingJob)
            .filter(
                ProcessingJob.status == JobStatus.FAILED,
                ProcessingJob.attempts < ProcessingJob.max_attempts,
                ProcessingJob.created_at >= cutoff,
            )
            .all()
        )

        retried = 0
        for job in failed_jobs:
            if job.file_path and job.document_id:
                meta = job.job_metadata or {}
                self._process_extraction_job(
                    job_id=job.id,
                    document_id=job.document_id,
                    file_path=job.file_path,
                    enable_ocr=meta.get("enable_ocr", True),
                    force_reindex=meta.get("force_reindex", False),
                )
                retried += 1

        if retried > 0:
            logger.info(f"Retried {retried} failed processing jobs")

        return retried

    def recover_abandoned_jobs(self, db: Session, run_recovery: bool = False) -> int:
        """
        Recover jobs left in PROCESSING after an unexpected server interruption.
        Marks exhausted jobs as FAILED; resets retryable jobs to PENDING (and
        optionally runs them in background).
        """
        abandoned = (
            db.query(ProcessingJob)
            .filter(ProcessingJob.status == JobStatus.PROCESSING)
            .all()
        )
        if not abandoned:
            return 0

        recovered_ids: list[tuple[int, int, str, dict]] = []
        for job in abandoned:
            if (job.attempts or 0) >= (job.max_attempts or self.DEFAULT_MAX_ATTEMPTS):
                job.status = JobStatus.FAILED
                job.current_stage = "failed"
                job.completed_at = datetime.now(timezone.utc)
                job.last_error = "Abandoned after server interruption; max attempts reached"
                if job.document_id:
                    doc = db.query(LegalDocument).filter(LegalDocument.id == job.document_id).first()
                    if doc and doc.extraction_status == "processing":
                        doc.extraction_status = "failed"
            else:
                job.status = JobStatus.PENDING
                job.current_stage = "recovered_pending"
                job.last_error = "Recovered after server interruption"
                if job.document_id and job.file_path:
                    recovered_ids.append(
                        (job.id, job.document_id, job.file_path, job.job_metadata or {})
                    )
        db.commit()

        if run_recovery and recovered_ids:
            def _worker():
                for jid, did, fpath, meta in recovered_ids:
                    self._process_extraction_job(
                        job_id=jid,
                        document_id=did,
                        file_path=fpath,
                        enable_ocr=meta.get("enable_ocr", True),
                        force_reindex=meta.get("force_reindex", False),
                    )

            threading.Thread(target=_worker, name="recover-abandoned-jobs", daemon=True).start()

        logger.info(f"Recovered {len(abandoned)} abandoned processing job(s)")
        return len(abandoned)


background_processor = BackgroundProcessor()
