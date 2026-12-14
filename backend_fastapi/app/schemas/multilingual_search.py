"""Pydantic schemas for the multilingual semantic legal retrieval API."""

from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

SupportedLanguage = Literal["en", "ta", "hi"]
QueryLanguageOption = Literal["en", "ta", "hi", "auto"]


class MultilingualSearchRequest(BaseModel):
    """Request schema for multilingual semantic legal search."""
    
    query: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Legal search query in English, Tamil, or Hindi. Must not be empty or whitespace.",
        examples=["fundamental rights under Article 21", "அடிப்படை உரிமைகள்", "मौलिक अधिकार"],
    )
    query_language: Optional[QueryLanguageOption] = Field(
        default="auto",
        description="Query language code. 'auto' triggers automatic detection. Supported: 'en', 'ta', 'hi'.",
        examples=["auto", "en", "ta", "hi"],
    )
    document_language: Optional[SupportedLanguage] = Field(
        default=None,
        description="Optional filter to restrict results to documents in a specific language. Omit for cross-language retrieval.",
        examples=["en", "ta", "hi", None],
    )
    top_k: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Maximum number of unique documents to return. Range: 1-50.",
        examples=[5, 10, 20],
    )

    @field_validator("query")
    @classmethod
    def _strip_and_validate_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query must not be empty or whitespace.")
        return cleaned


class MultilingualSearchResultItem(BaseModel):
    """Single result item in multilingual search response."""
    model_config = ConfigDict(protected_namespaces=())

    match_kind: Optional[str] = None
    retrieval_score: Optional[float] = None
    document_id: int = Field(..., description="Internal database ID of the legal document.")
    doc_id: str = Field(..., description="External reference ID (e.g., Indian Kanoon tid or 'local-N').")
    external_id: Optional[str] = Field(None, description="External system identifier if available.")
    title: str = Field(..., description="Document title or case name.")
    case_name: Optional[str] = Field(None, description="Normalized case name.")
    court: Optional[str] = Field(None, description="Court name (e.g., 'Supreme Court of India').")
    case_number: Optional[str] = Field(None, description="Extracted case number from judgment header.")
    citation: Optional[str] = Field(None, description="Legal citation.")
    year: Optional[int] = Field(None, description="Year of judgment.")
    category: Optional[str] = Field(None, description="Document category (ACT, LANDMARK_CASE, JUDGMENT).")
    document_type: Optional[str] = Field(None, description="Classified legal document type (judgment, order, petition, etc.).")
    display_document_type: Optional[str] = Field(None, description="Presentation type resolved from source metadata and title.")
    detected_language: Optional[str] = Field(None, description="Document-level detected language.")
    document_language: str = Field(..., description="Detected language of the document: 'en', 'ta', or 'hi'.")
    similarity_score: float = Field(..., description="Cosine similarity score. Range: -1.0 to 1.0. Higher = more similar.")
    similarity_percent: float = Field(..., description="Similarity as percentage. Range: -100.0 to 100.0.")
    source: Optional[str] = Field(None, description="Document source (e.g., 'indian_kanoon').")
    source_url: Optional[str] = Field(None, description="URL to view the document online.")
    matched_chunk_index: int = Field(..., description="Index of the best-matching chunk within the document.")
    matched_snippet: Optional[str] = Field(None, description="Text excerpt from the best-matching chunk.")
    summary: Optional[str] = None
    model_name: str = Field(..., description="Embedding model used: 'BAAI/bge-m3'.")


class MultilingualSearchResponse(BaseModel):
    """Response schema for multilingual semantic search."""
    model_config = ConfigDict(protected_namespaces=())

    status: str = "found"
    strategy: str = "semantic"
    concepts: list[dict] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    success: bool = Field(default=True, description="Indicates if the search completed successfully.")
    message: str = Field(..., description="Human-readable status message.")
    query: str = Field(..., description="The original search query.")
    query_language: str = Field(..., description="Detected or provided query language.")
    document_language_filter: Optional[str] = Field(None, description="Language filter applied, if any.")
    model_name: str = Field(..., description="Embedding model used for search.")
    embedding_dim: int = Field(..., description="Embedding dimension (1024 for BGE-M3).")
    top_k: int = Field(..., description="Maximum results requested.")
    total_results: int = Field(..., description="Number of results returned.")
    results: list[MultilingualSearchResultItem] = Field(default_factory=list, description="Ranked search results.")
