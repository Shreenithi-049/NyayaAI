"""Multilingual Semantic Search API routes (BAAI/bge-m3, 1024-dim)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.multilingual_search import (
    MultilingualSearchRequest,
    MultilingualSearchResponse,
    QueryLanguageOption,
    SupportedLanguage,
)
from app.services.multilingual_search_service import multilingual_search_service

router = APIRouter(
    prefix="/research",
    tags=["Multilingual Legal Search"],
)


def _execute_search(
    db: Session,
    query: str,
    query_language: Optional[str],
    document_language: Optional[str],
    top_k: int,
) -> MultilingualSearchResponse:
    try:
        payload = multilingual_search_service.search(
            official_only=True,
            db=db,
            query=query,
            query_language=query_language,
            document_language=document_language,
            top_k=top_k,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        logger.error("Multilingual search embedding failed ({})", type(exc.__cause__ or exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Multilingual search model is unavailable. Please try again.",
        ) from exc
    except MemoryError as exc:
        logger.error("Multilingual search ran out of memory")
        raise HTTPException(status_code=503, detail="Multilingual search is temporarily unavailable.") from exc
    except Exception as exc:
        logger.error("Multilingual search failed ({})", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Multilingual semantic search failed.",
        ) from exc

    return MultilingualSearchResponse(
        success=True,
        message=f"Found {payload['total_results']} multilingual result(s).",
        **payload,
    )


@router.post(
    "/multilingual-search",
    response_model=MultilingualSearchResponse,
    summary="Multilingual semantic legal search (POST)",
    description="""
**Multilingual Semantic Search using BAAI/bge-m3 (1024-dimensional embeddings)**

Search indexed legal judgments across English, Tamil, and Hindi using cross-language
semantic similarity. A Tamil query can retrieve English documents with the same legal
meaning, and vice versa.

**Supported Languages:**
- `en` — English
- `ta` — Tamil  
- `hi` — Hindi

**Cross-language Retrieval:**
- Tamil query → English documents
- Hindi query → English documents
- English query → Tamil/Hindi documents
- Same-language retrieval (Tamil→Tamil, Hindi→Hindi)

**Request Fields:**
- `query` — Legal search query (1-4000 chars)
- `query_language` — Language code or 'auto' for detection
- `document_language` — Optional filter to restrict results to one language
- `top_k` — Maximum results (1-50, default 10)

**Similarity Score:** Range -1.0 to 1.0. Higher = more semantically similar.
""",
)
def multilingual_search_post(
    request: MultilingualSearchRequest,
    db: Session = Depends(get_db),
):
    """
    Search indexed legal judgments across English, Tamil, and Hindi using BGE-M3
    embeddings, returning ranked unique documents with cross-language support.
    """
    return _execute_search(
        db=db,
        query=request.query,
        query_language=request.query_language,
        document_language=request.document_language,
        top_k=request.top_k,
    )


@router.get(
    "/multilingual-search",
    response_model=MultilingualSearchResponse,
    summary="Multilingual semantic legal search (GET)",
    description="""
GET variant of multilingual semantic search using query parameters.

See POST /api/research/multilingual-search for full documentation.

**Query Parameters:**
- `query` — Legal search query (required, 1-4000 chars)
- `query_language` — Language code: en/ta/hi/auto (default: auto)
- `document_language` — Optional filter: en/ta/hi
- `top_k` — Maximum results 1-50 (default: 10)
""",
)
def multilingual_search_get(
    query: str = Query(..., min_length=1, max_length=4000),
    query_language: Optional[QueryLanguageOption] = Query(default="auto"),
    document_language: Optional[SupportedLanguage] = Query(default=None),
    top_k: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """GET variant of multilingual semantic search using query parameters."""
    return _execute_search(
        db=db,
        query=query,
        query_language=query_language,
        document_language=document_language,
        top_k=top_k,
    )
