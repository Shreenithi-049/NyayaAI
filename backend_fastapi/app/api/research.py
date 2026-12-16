import json
import os
import sys
import logging
import re

from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from app.core.database import get_db, SessionLocal
from app.api.document_reader import resolve_document, _body
from app.services.legal_plaintext import plain
from app.services import hybrid_search
from app.services import search_growth
from typing import Literal
from fastapi import Query
from app.middleware.auth import get_current_user
from app.models.legal_document import LegalDocument
from app.repositories import document_repository
from app.services.document_display_type import display_document_type
from app.services.query_intelligence import understand, score, normalize, evidence_terms, merge_research
from app.services.multilingual_embedding_service import multilingual_embedding_service
from app.services.legal_document_presentation import (
    COURT_TYPES, STATUTORY_TYPES, clean_overview, document_text, fact_excerpt, legal_references,
)
from app.services.semantic_search_service import semantic_search_service
from app.services.decision_support_service import decision_support_service
from app.services import indian_kanoon_service
from app.services.ik_ingestion_service import ingest_ik_result, save_metadata
from app.services.acquisition import Pause, Unavailable
from app.services.pdf_download_service import generate_pdf_from_text
from app.services.multilingual_indexing_service import multilingual_indexing_service

router = APIRouter(
    prefix="/research",
    tags=["Legal Research"]
)

logger = logging.getLogger(__name__)

# Configure loguru for compatibility
from loguru import logger as loguru_logger
loguru_logger.remove()
loguru_logger.add(sys.stderr, level="INFO")


# ══════════════════════════════════════════════════════════════════════════════
# GET /api/research/search  (existing — unchanged)
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/search")
def search_cases(query: str = Query(min_length=1,max_length=4000),
                 original_query: str | None = None, query_language: str | None = None,
                 source: Literal["local","live","all"] = "all", page: int = Query(0,ge=0,le=999),
                 limit: int = Query(10,ge=1,le=50), court: str = Query("",max_length=150),
                 start: int | None = Query(None,ge=1000,le=9999),
                 end: int | None = Query(None,ge=1000,le=9999),
                 kind: Literal["all","judgment","act","statutory_provision","unclassified"] = "all",
                 db: Session = Depends(get_db), current_user=Depends(get_current_user),
                 background_tasks: BackgroundTasks = None):
    if not query.strip() or (start and end and start>end):
        raise HTTPException(422, "Invalid query or year range")
    result = hybrid_search.retrieve(db, query, source=source, page=page, limit=limit, court=court,
                                    start=start, end=end, kind=kind)
    if original_query:
        result["original_query"] = original_query
    if query_language:
        result["query_language"] = query_language
    if source != "local":
        search_growth.schedule(background_tasks, result["results"])
    return result


@router.get("/case/{external_id}")
def get_case_detail(
    external_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Read local evidence or temporarily retrieve provider text without automatic ingestion."""
    doc = _get_document_by_case_key(db, external_id)

    # ── Case already fully processed ─────────────────────────────────────────
    if doc and _body(doc)[1] == "document":
        similar = _get_similar(db, doc)
        detail = _doc_to_detail(doc)
        detail["ai_analysis"] = (
            decision_support_service.analyze(doc, doc.title) if detail["display_document_type"] in COURT_TYPES else None
        )
        detail["similar_cases"] = similar
        return {"success": True, "data": detail}

    # ── Fetch full detail from Indian Kanoon ──────────────────────────────────
    # Local repository documents do not have an Indian Kanoon identifier. Their
    # stored details are still useful and can be downloaded as a generated PDF.
    if doc and _is_local_case_key(external_id):
        detail = _doc_to_detail(doc)
        detail["ai_analysis"] = (
            decision_support_service.analyze(doc, doc.title) if detail["display_document_type"] in COURT_TYPES else None
        )
        detail["similar_cases"] = _get_similar(db, doc)
        return {"success": True, "data": detail}

    tid = document_repository.normalize_tid(external_id)
    if not tid:
        raise HTTPException(404, "Unknown provider ID")
    external, _, _, _, warning = resolve_document("ik-" + tid, db, current_user)
    return {"success": True, "data": {**_doc_to_detail(external), "similar_cases": [], "ai_analysis": None},
            "warnings": [warning] if warning else []}


@router.get("/case/{external_id}/download")
def download_case_pdf(
    external_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Download the PDF for a case by its Indian Kanoon external_id.
    Checks local pdf_path first; downloads/generates from IK if not cached.
    Returns 200 with PDF, 404 if case not found, 500 on generation failure.
    """
    doc = _get_document_by_case_key(db, external_id)

    tid = document_repository.provider_id(doc) if doc else document_repository.normalize_tid(external_id)
    if tid and (not doc or _body(doc)[1] != "document"):
        # An excerpt row must not trigger a persistent PDF write or a misleading excerpt download.
        from io import BytesIO
        from fastapi.responses import Response
        from app.services.pdf_download_service import _generate_pdf
        external, body, scope, _, warning = resolve_document("ik-" + tid, db, current_user)
        if warning or scope != "document":
            raise HTTPException(503, warning or "Full text unavailable")
        output = BytesIO()
        if not _generate_pdf(output, plain(external.title, inline=True), body):
            raise HTTPException(503, "Could not generate document copy")
        return Response(output.getvalue(), media_type="application/pdf",
                        headers={"Cache-Control": "no-store",
                                 "Content-Disposition": f'attachment; filename="judgment-{tid}.pdf"'})
    if not doc:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "success": False,
                "message": "Case not found in database.",
                "details": f"No case found with external_id: {external_id}",
                "data": None,
            },
        )

    # Check an uploaded/cached PDF first. Local repository documents commonly
    # use file_path while Indian Kanoon documents use pdf_path.
    cached_pdf_path = next(
        (
            path for path in (doc.pdf_path, doc.file_path)
            if path and path.lower().endswith(".pdf") and os.path.isfile(path)
        ),
        None,
    )
    if cached_pdf_path:
        return FileResponse(
            path=cached_pdf_path,
            media_type="application/pdf",
            filename=os.path.basename(cached_pdf_path),
        )

    # Generate PDF from judgment_text (fallback - always available for processed cases)
    title = plain(doc.title, inline=True) or external_id
    judgment_text, _ = _body(doc)
    
    if not judgment_text.strip():
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={
                "success": False,
                "message": "Judgment text not available for PDF generation.",
                "details": "The case judgment text is empty or missing.",
                "data": None,
            },
        )

    try:
        pdf_path = generate_pdf_from_text(title, judgment_text, external_id)
        
        if not pdf_path:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "success": False,
                    "message": "PDF generation failed.",
                    "details": "Failed to generate PDF from judgment text. Check server logs for details.",
                    "data": None,
                },
            )
        
        # Update document with PDF path
        doc.pdf_path = pdf_path
        doc.file_type = "PDF"
        db.commit()
        
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename=os.path.basename(pdf_path),
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"PDF download failed for {external_id}: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "message": "Server error while generating PDF.",
                "details": str(e),
                "data": None,
            },
        )


# ══════════════════════════════════════════════════════════════════════════════
# POST /api/research/case/{external_id}/add-to-repository
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/case/{external_id}/add-to-repository")
def add_to_repository(
    external_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Load the provider body, publish current indexes, and generate a PDF when available."""
    import shutil
    if os.getenv("IK_ALLOW_DOCUMENT_RETENTION") != "1":
        raise HTTPException(403, "Persistent provider storage is disabled")
    if shutil.disk_usage(os.getcwd()).free < 4 * 1024**3:
        raise HTTPException(507, "Storage reserve reached")
    external_id = document_repository.normalize_tid(external_id)
    if not external_id:
        raise HTTPException(status_code=400, detail="An Indian Kanoon document ID is required.")
    # Already fully ingested with text and embedding?
    existing = document_repository.get_by_external_id(db, external_id)
    if existing and existing.embedding and existing.judgment_text:
        multilingual_indexing_service.ensure_indexed(db, existing)
        return {
            "success": True,
            "message": "Case already exists in the Legal Repository.",
            "data": {"id": existing.id, "title": existing.title},
        }

    # Fetch metadata
    ik_data = indian_kanoon_service.fetch_document_metadata(external_id)
    if not ik_data:
        raise HTTPException(
            status_code=502,
            detail="Could not fetch case details from Indian Kanoon.",
        )

    try:
        saved = save_metadata(db, external_id, ik_data, pdf=True)
    except Unavailable:
        raise HTTPException(404, "Provider document unavailable") from None
    except Pause:
        raise HTTPException(503, "Document indexing unavailable") from None

    return {
        "success": True,
        "message": "Case added successfully to Legal Repository.",
        "data": {"id": saved.id, "title": saved.title},
    }


# ── Private helpers ───────────────────────────────────────────────────────────

def _get_similar(db, doc) -> list:
    """Return similar cases using stored embedding."""
    if not doc.embedding:
        return []
    try:
        emb_vec = json.loads(doc.embedding)
        return semantic_search_service.search_similar_documents(db, emb_vec, doc.id, top_k=5)
    except Exception:
        return []


def _is_local_case_key(case_key: str) -> bool:
    return case_key.startswith("local-") and case_key[6:].isdigit()


def _get_document_by_case_key(db: Session, case_key: str) -> LegalDocument | None:
    """Resolve either an Indian Kanoon external ID or a local-document route key."""
    if _is_local_case_key(case_key):
        return document_repository.get_official_by_id(db, int(case_key[6:]))
    return document_repository.get_by_external_id(db, case_key)


def _doc_to_detail(doc: LegalDocument) -> dict:
    category = doc.category.value if doc.category else None
    document_type = display_document_type(doc.title, category, doc.document_type, doc.court)
    text, text_kind = document_text(doc)
    references = legal_references(doc.title, text, doc.acts_sections)
    court_document = document_type in COURT_TYPES
    summary = clean_overview(doc.summary, doc.title)
    description = clean_overview(doc.description, doc.title)
    statutory_text = None
    if document_type in STATUTORY_TYPES:
        statutory_text = clean_overview(text, doc.title) or text
        if description and statutory_text.startswith(description):
            description = None
        if summary and statutory_text.startswith(summary):
            summary = None
        # IK often concatenates lettered clauses. Preserve each literal label.
        statutory_text = re.sub(r"(?<=;)[ \t]*(?=\([a-z]\))", "\n", statutory_text)
        statutory_text = re.sub(r"(?m)^(\([a-z]\))(?=\w)", r"\1 ", statutory_text)
    if summary == description:
        description = None
    return {
        "id":             doc.id,
        "external_id":    doc.external_id,
        "title":          plain(doc.title, inline=True),
        "court":          doc.court,
        "year":           doc.year,
        "date":           doc.judgment_date,
        "citation":       doc.citation,
        "source":         doc.source,
        "document_url":   doc.document_url,
        "judges":         doc.judges,
        "description":    description,
        "summary":        summary,
        "judgment_text":  text,
        "text_kind":      text_kind,
        "statutory_text": statutory_text,
        "legal_references": references,
        "acts_sections":  ", ".join(item["reference"] for item in references),
        "case_facts":     fact_excerpt(doc.case_facts, text) if court_document else None,
        "legal_issues":   doc.legal_issues if court_document else None,
        "arguments":      doc.arguments if court_document else None,
        "court_reasoning":doc.court_reasoning if court_document else None,
        "final_decision": doc.final_decision if court_document else None,
        "pdf_path":       doc.pdf_path,
        "tags":           doc.tags,
        "category":       category,
        "display_document_type": document_type,
    }
