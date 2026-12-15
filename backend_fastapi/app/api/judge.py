"""Judge-only judicial intelligence endpoints."""

import json
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from app.services import search_growth
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.middleware.auth import require_judge
from app.models.analysis_result import AnalysisResult, AnalysisType
from app.repositories.document_repository import official_documents, get_by_external_id, get_official_by_id, provider_id
from app.services.semantic_search_service import semantic_search_service
from app.models.legal_document import LegalDocument
from app.services.judgment_comparison_service import judgment_comparison_service
from app.services.precedent_analysis_service import precedent_analysis_service
from app.services.legal_reasoning_service import legal_reasoning_service
from app.services.case_law_synthesis_service import case_law_synthesis_service
from app.services.indian_kanoon_service import search_judgments
from app.services import hybrid_search

router = APIRouter(prefix="/judge", tags=["Judicial Intelligence"])


def _save(db: Session, user_id: int, analysis_type: AnalysisType, case_ids: list[str], result: dict) -> None:
    db.add(AnalysisResult(user_id=user_id, analysis_type=analysis_type, case_ids=json.dumps(case_ids), result_json=json.dumps(result)))
    db.commit()


def _document(db: Session, case_id: str):
    if case_id.startswith("local-") and case_id[6:].isdigit():
        doc = get_official_by_id(db, int(case_id[6:]))
    else:
        doc = get_by_external_id(db, case_id)
        if not doc:
            try:
                doc = hybrid_search.full_document(case_id)
            except hybrid_search.SourceUnavailable as exc:
                raise HTTPException(503, str(exc)) from None
    if not doc:
        raise HTTPException(status_code=404, detail="Judgment not found in the repository.")
    return doc


@router.get("/judgments")
def list_judgments(query: str = "", court: str = "", year: int | None = None, db: Session = Depends(get_db), current_user=Depends(require_judge), background_tasks: BackgroundTasks = None):
    payload = {"results": [], "warnings": []}
    if query:
        q = hybrid_search.english_query(query)
        hits = semantic_search_service.search(db, q, top_k=50, decisions=True, court=court,
                                             start=year or 0, end=year or 9999)
        local = []
        for hit in hits:
            doc = get_official_by_id(db,hit["id"])
            if doc:
                local.append(dict(hit, title=doc.title, court=doc.court, year=doc.year,
                    doc_id=provider_id(doc) or f"local-{doc.id}", display_document_type="judgment",
                    retrieval_score=hit.get("retrieval_score",0)))
        payload = hybrid_search.retrieve(db, q, kind="judgment", limit=50, court=court,
                                         start=year, end=year, local_rows=local)
        docs = [hybrid_search.evidence_document(db, row) for row in payload["results"]]
        search_growth.schedule(background_tasks, payload["results"])
    else:
        statement = official_documents(db).filter(LegalDocument.judgment_text.isnot(None))
        if court:
            statement = statement.filter(LegalDocument.court.ilike(f"%{court}%"))
        if year:
            statement = statement.filter(LegalDocument.year == year)
        docs = statement.order_by(LegalDocument.year.desc()).limit(100).all()
    return {"success": True, "warnings": payload["warnings"], "data": [
        {"id": provider_id(doc) or f"local-{doc.id}", "title": doc.title, "court": doc.court,
         "year": doc.year, "citation": doc.citation, "bench": doc.judges, "acts_sections": doc.acts_sections,
         "source_url":doc.document_url, "origin":"live" if doc.id is None else "local"} for doc in docs if doc]}


@router.post("/judgment-comparison")
def compare(payload: dict[str, Any], db: Session = Depends(get_db), current_user=Depends(require_judge)):
    case1, case2 = payload.get("case1_id"), payload.get("case2_id")
    if not case1 or not case2 or case1 == case2:
        raise HTTPException(status_code=400, detail="Provide two different judgment IDs.")
    result = judgment_comparison_service.compare_judgments(db, str(case1), str(case2))
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    _save(db, current_user.id, AnalysisType.JUDGMENT_COMPARISON, [str(case1), str(case2)], result)
    return {"success": True, "data": result}


@router.post("/precedent-analysis")
def precedent_analysis(payload: dict[str, Any], db: Session = Depends(get_db), current_user=Depends(require_judge)):
    issue = (payload.get("issue") or payload.get("context") or "").strip()
    if not issue:
        raise HTTPException(status_code=400, detail="A legal issue or case context is required.")
    result = precedent_analysis_service.analyze(db, issue)
    _save(db, current_user.id, AnalysisType.PRECEDENT_ANALYSIS, [], result)
    return {"success": True, "data": result}


@router.get("/legal-reasoning/{case_id}")
def legal_reasoning(case_id: str, db: Session = Depends(get_db), current_user=Depends(require_judge)):
    result = legal_reasoning_service.extract(_document(db, case_id))
    _save(db, current_user.id, AnalysisType.LEGAL_REASONING, [case_id], result)
    return {"success": True, "data": result}


@router.post("/case-law-synthesis")
def case_law_synthesis(payload: dict[str, Any], db: Session = Depends(get_db), current_user=Depends(require_judge)):
    topic = (payload.get("topic") or "").strip()
    if not topic:
        raise HTTPException(status_code=400, detail="A legal topic is required.")
    result = case_law_synthesis_service.synthesize(db, topic)
    _save(db, current_user.id, AnalysisType.CASE_LAW_SYNTHESIS, [], result)
    return {"success": True, "data": result}
