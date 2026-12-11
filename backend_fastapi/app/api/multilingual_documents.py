"""Multilingual document processing, NER, classification, and metadata API routes."""

from typing import Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.middleware.auth import get_current_user, require_role
from app.models.user import Role, User
from app.schemas.dashboard import ApiResponse
from app.services.background_processor import background_processor
from app.services.multilingual_document_service import multilingual_document_service

router = APIRouter(prefix="/multilingual-documents", tags=["Multilingual Documents"])


class MetadataCorrectionRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=500)
    court: Optional[str] = Field(default=None, max_length=255)
    citation: Optional[str] = Field(default=None, max_length=255)
    year: Optional[int] = Field(default=None, ge=1800, le=2100)
    judges: Optional[str] = Field(default=None, max_length=500)
    judgment_date: Optional[str] = Field(default=None, max_length=100)
    document_type: Optional[
        Literal[
            "judgment",
            "order",
            "petition",
            "appeal",
            "legal_notice",
            "contract",
            "act",
            "other",
            "unclassified",
        ]
    ] = None
    extracted_text: Optional[str] = None


class EntityVerificationRequest(BaseModel):
    verification_status: Literal["verified", "rejected", "uncertain", "unverified"]
    entity_text: Optional[str] = Field(default=None, max_length=500)


@router.post("/upload", status_code=202)
def upload_multilingual(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    category: str = Form(...),
    description: Optional[str] = Form(None),
    citation: Optional[str] = Form(None),
    year: Optional[str] = Form(None),
    court: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    enable_ocr: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a multilingual PDF document with OCR, NER, classification, and indexing.
    Returns immediately with a job ID for tracking extraction progress.
    """
    result = multilingual_document_service.upload_with_extraction(
        db=db,
        file=file,
        title=title,
        category=category,
        description=description,
        citation=citation,
        year=year,
        court=court,
        tags=tags,
        enable_ocr=enable_ocr,
        admin=current_user,
        background_tasks=background_tasks,
    )

    return JSONResponse(
        status_code=202,
        content={
            "success": True,
            "message": "Document uploaded, processing in progress",
            "data": result,
        },
    )


@router.get("/jobs/{job_id}")
def get_job_status(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the status of a document processing job."""
    job_status = background_processor.get_job_status(db, job_id)
    if not job_status:
        return JSONResponse(
            status_code=404,
            content={"success": False, "message": "Job not found", "data": None},
        )

    return JSONResponse(
        content=ApiResponse.ok("Job status retrieved", job_status).model_dump(mode="json")
    )


@router.post("/jobs/{job_id}/retry")
def retry_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)),
):
    """Retry a failed processing job if attempts remain."""
    job = background_processor.retry_job(db, job_id, run_sync=True)
    if not job:
        return JSONResponse(
            status_code=404,
            content={"success": False, "message": "Job not found", "data": None},
        )
    return JSONResponse(
        content=ApiResponse.ok(
            "Job retry processed",
            background_processor.get_job_status(db, job.id),
        ).model_dump(mode="json")
    )


@router.post("/{doc_id}/reprocess")
def reprocess_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    enable_ocr: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)),
):
    """Re-extract, re-analyze, and re-index a document."""
    result = multilingual_document_service.reprocess_document(
        db=db,
        document_id=doc_id,
        enable_ocr=enable_ocr,
        background_tasks=background_tasks,
    )

    if not result:
        return JSONResponse(
            status_code=404,
            content={"success": False, "message": "Document not found", "data": None},
        )

    return JSONResponse(
        status_code=202,
        content={
            "success": True,
            "message": "Re-processing queued",
            "data": result,
        },
    )


@router.get("/{doc_id}/status")
def get_document_processing_status(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get extraction, NER, classification, and multilingual indexing status for a document."""
    data = multilingual_document_service.get_processing_status(db, doc_id)
    if not data:
        raise HTTPException(status_code=404, detail="Document not found")
    return JSONResponse(
        content=ApiResponse.ok("Processing status retrieved", data).model_dump(mode="json")
    )


@router.get("/{doc_id}/entities")
def get_document_entities(
    doc_id: int,
    entity_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get extracted multilingual legal entities for a document."""
    data = multilingual_document_service.get_document_entities(
        db=db,
        document_id=doc_id,
        entity_type=entity_type,
    )
    if not data:
        raise HTTPException(status_code=404, detail="Document not found")
    return JSONResponse(
        content=ApiResponse.ok("Document entities retrieved", data).model_dump(mode="json")
    )


@router.patch("/{doc_id}/entities/{entity_id}")
def verify_document_entity(
    doc_id: int,
    entity_id: int,
    payload: EntityVerificationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)),
):
    """Verify, reject, or correct an extracted legal entity."""
    updated = multilingual_document_service.verify_entity(
        db=db,
        document_id=doc_id,
        entity_id=entity_id,
        verification_status=payload.verification_status,
        corrected_text=payload.entity_text,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Entity not found")
    return JSONResponse(
        content=ApiResponse.ok("Entity updated", updated).model_dump(mode="json")
    )


@router.get("/{doc_id}/metadata")
def get_document_metadata(
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get document classification, extracted metadata, and audit history."""
    data = multilingual_document_service.get_document_metadata(db, doc_id)
    if not data:
        raise HTTPException(status_code=404, detail="Document not found")
    return JSONResponse(
        content=ApiResponse.ok("Document metadata retrieved", data).model_dump(mode="json")
    )


@router.patch("/{doc_id}/metadata")
def correct_document_metadata(
    doc_id: int,
    payload: MetadataCorrectionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)),
):
    """Correct extracted metadata or extracted text while preserving original audit trail."""
    corrections = payload.model_dump(exclude_unset=True)
    if not corrections:
        raise HTTPException(status_code=400, detail="No metadata fields provided")

    data = multilingual_document_service.correct_metadata(
        db=db,
        document_id=doc_id,
        corrections=corrections,
        actor=current_user,
    )
    if not data:
        raise HTTPException(status_code=404, detail="Document not found")
    return JSONResponse(
        content=ApiResponse.ok("Metadata updated", data).model_dump(mode="json")
    )
