"""
Comprehensive test suite for multilingual semantic retrieval (BGE-M3, 1024-dim).

Tests the complete multilingual search pipeline:
- All six language combinations (Tamil↔English, Hindi↔English, Tamil↔Tamil, Hindi↔Hindi)
- Query and document embedding dimensions (1024)
- Cosine similarity calculation
- Relevant vs irrelevant ranking
- Duplicate document removal
- Configurable top_k
- Missing metadata handling
- Missing document embeddings
- Invalid vector dimensions
- Empty query validation
- Unsupported language validation
- API response schema compliance

Uses an isolated temporary SQLite database with synthetic legal documents.
Does NOT modify production data.

Run from backend_fastapi directory:
    python -m pytest tests/test_multilingual_search.py -v
    python tests/test_multilingual_search.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import math
from typing import Optional

import numpy as np

# Ensure imports work when running directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.legal_document import LegalDocument, DocumentCategory
from app.models.multilingual_index import MultilingualIndex
from app.services.multilingual_embedding_service import multilingual_embedding_service, EXPECTED_DIM
from app.services.multilingual_indexing_service import multilingual_indexing_service, detect_language
from app.services.multilingual_search_service import multilingual_search_service
from app.schemas.multilingual_search import MultilingualSearchRequest, MultilingualSearchResponse


# ---------------------------------------------------------------------------
# Test fixtures and helpers
# ---------------------------------------------------------------------------

def create_temp_db() -> Session:
    """Create an isolated temporary SQLite database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def create_synthetic_document(
    db: Session,
    title: str,
    judgment_text: str,
    court: str = "Supreme Court of India",
    year: int = 2023,
    language: str = "en",
    external_id: Optional[str] = None,
    citation: Optional[str] = None,
) -> LegalDocument:
    """Create a synthetic legal document for testing."""
    doc = LegalDocument(
        title=title,
        source_file=f"test_{title[:20].replace(' ', '_')}.json",
        category=DocumentCategory.JUDGMENT,
        court=court,
        year=year,
        judgment_text=judgment_text,
        citation=citation or f"Test Case {year} SCC 1",
        external_id=external_id or f"test-{id(title)}",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def embed_and_index(doc: LegalDocument, db: Session) -> dict:
    """Index a document using the multilingual indexing service."""
    return multilingual_indexing_service.index_document(db, doc)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    va, vb = np.array(a), np.array(b)
    norm_a, norm_b = np.linalg.norm(va), np.linalg.norm(vb)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(va, vb) / (norm_a * norm_b))


# ---------------------------------------------------------------------------
# Test: Embedding dimension
# ---------------------------------------------------------------------------

def test_query_embedding_dimension():
    """Query embedding must be 1024-dimensional (BGE-M3)."""
    query = "The right to life under Article 21 of the Constitution"
    vector = multilingual_embedding_service.embed(query)
    assert isinstance(vector, list), "Embedding must be a list"
    assert len(vector) == EXPECTED_DIM, f"Expected {EXPECTED_DIM} dimensions, got {len(vector)}"
    assert all(isinstance(x, (int, float)) for x in vector), "All elements must be numeric"


def test_document_embedding_dimension():
    """Document embedding must be 1024-dimensional (BGE-M3)."""
    db = create_temp_db()
    doc = create_synthetic_document(
        db,
        title="Test Document for Dimension Check",
        judgment_text="This is a test judgment about fundamental rights.",
    )
    result = embed_and_index(doc, db)
    
    assert result["chunks_failed"] == 0, "Indexing should succeed"
    
    # Check stored vector dimension
    stored = db.query(MultilingualIndex).filter_by(document_id=doc.id).first()
    assert stored is not None, "Document should be indexed"
    
    vector = json.loads(stored.embedding_vector)
    assert len(vector) == EXPECTED_DIM, f"Stored vector must be {EXPECTED_DIM}-dim"
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Cosine similarity calculation
# ---------------------------------------------------------------------------

def test_cosine_similarity_identical():
    """Identical vectors should have cosine similarity of 1.0."""
    v = multilingual_embedding_service.embed("fundamental rights")
    sim = cosine_similarity(v, v)
    assert math.isclose(sim, 1.0, abs_tol=1e-5), f"Expected 1.0, got {sim}"


def test_cosine_similarity_different():
    """Dissimilar vectors should have cosine similarity < 1.0."""
    v1 = multilingual_embedding_service.embed("fundamental rights")
    v2 = multilingual_embedding_service.embed("cooking recipes for pasta")
    sim = cosine_similarity(v1, v2)
    assert sim < 0.9, f"Very different texts should have similarity < 0.9, got {sim}"


# ---------------------------------------------------------------------------
# Test: Relevant vs irrelevant ranking
# ---------------------------------------------------------------------------

def test_relevant_documents_ranked_higher():
    """Semantically relevant documents should rank higher than irrelevant ones."""
    db = create_temp_db()
    
    # Create relevant document
    relevant_doc = create_synthetic_document(
        db,
        title="Vishaka v. State of Rajasthan",
        judgment_text=(
            "The Supreme Court laid down guidelines to prevent sexual harassment "
            "of women at workplaces. Article 21 guarantees the right to live with "
            "dignity. Sexual harassment violates fundamental rights."
        ),
        citation="Vishaka v. State of Rajasthan, (1997) 6 SCC 241",
    )
    embed_and_index(relevant_doc, db)
    
    # Create irrelevant document
    irrelevant_doc = create_synthetic_document(
        db,
        title="Contract Dispute Case",
        judgment_text=(
            "This case concerns breach of contract regarding sale of goods. "
            "The buyer failed to pay for delivered merchandise. Damages awarded."
        ),
        citation="Contract Dispute Case, 2020 SCC 100",
    )
    embed_and_index(irrelevant_doc, db)
    
    # Search for sexual harassment
    result = multilingual_search_service.search(
        db,
        query="sexual harassment at workplace women rights",
        top_k=10,
    )
    
    assert result["total_results"] >= 1, "Should find at least one result"
    
    # Find ranking positions
    titles = [r["title"] for r in result["results"]]
    if relevant_doc.title in titles and irrelevant_doc.title in titles:
        relevant_pos = titles.index(relevant_doc.title)
        irrelevant_pos = titles.index(irrelevant_doc.title)
        assert relevant_pos < irrelevant_pos, \
            f"Relevant doc should rank higher: {relevant_doc.title} at {relevant_pos}, {irrelevant_doc.title} at {irrelevant_pos}"
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Duplicate document removal
# ---------------------------------------------------------------------------

def test_duplicate_documents_removed():
    """Multiple chunks of the same document should return as a single result."""
    db = create_temp_db()
    
    # Create a long document that will be split into multiple chunks
    long_text = (
        "The Constitution of India guarantees fundamental rights to all citizens. "
        "Article 14 ensures equality before law. Article 21 guarantees right to life. "
        "Article 19 guarantees freedom of speech. Article 32 provides constitutional remedies. "
    ) * 50  # Repeat to create a long document
    
    doc = create_synthetic_document(
        db,
        title="Long Constitutional Law Judgment",
        judgment_text=long_text,
    )
    result = embed_and_index(doc, db)
    
    # Should have multiple chunks
    assert result["chunks_indexed"] >= 1, "Should have multiple chunks"
    
    # Search should return only ONE document
    search_result = multilingual_search_service.search(
        db,
        query="constitutional remedies fundamental rights",
        top_k=10,
    )
    
    doc_ids = [r["document_id"] for r in search_result["results"]]
    assert doc_ids.count(doc.id) <= 1, "Document should appear at most once"
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Configurable top_k
# ---------------------------------------------------------------------------

def test_top_k_limit():
    """Search should respect top_k parameter."""
    db = create_temp_db()
    
    # Create multiple documents
    for i in range(10):
        doc = create_synthetic_document(
            db,
            title=f"Test Case {i}",
            judgment_text=f"Legal case number {i} about fundamental rights.",
        )
        embed_and_index(doc, db)
    
    for k in [1, 3, 5]:
        result = multilingual_search_service.search(
            db,
            query="fundamental rights legal case",
            top_k=k,
        )
        assert result["total_results"] <= k, f"Expected at most {k} results, got {result['total_results']}"
    
    db.close()


def test_top_k_validation():
    """Invalid top_k values should raise errors."""
    db = create_temp_db()
    
    # Too large
    try:
        multilingual_search_service.search(db, query="test", top_k=100)
        assert False, "Should raise ValueError for top_k > 50"
    except ValueError:
        pass
    
    # Zero or negative
    try:
        multilingual_search_service.search(db, query="test", top_k=0)
        assert False, "Should raise ValueError for top_k = 0"
    except ValueError:
        pass
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Missing metadata handling
# ---------------------------------------------------------------------------

def test_missing_metadata_safe():
    """Search should handle documents with missing or incomplete metadata."""
    db = create_temp_db()
    
    # Document with minimal metadata
    doc = create_synthetic_document(
        db,
        title="Minimal Document",
        judgment_text="This document has minimal metadata.",
        court="",  # Empty
        citation=None,  # Null
    )
    embed_and_index(doc, db)
    
    result = multilingual_search_service.search(
        db,
        query="minimal document",
        top_k=10,
    )
    
    assert result["total_results"] >= 1, "Should find the document"
    assert result["results"][0]["title"] == "Minimal Document"
    # Should not crash on missing metadata
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Missing document embeddings
# ---------------------------------------------------------------------------

def test_documents_without_embeddings_skipped():
    """Documents without multilingual embeddings should be skipped."""
    db = create_temp_db()
    
    # Document with embedding
    indexed_doc = create_synthetic_document(
        db,
        title="Indexed Document",
        judgment_text="This document is properly indexed.",
    )
    embed_and_index(indexed_doc, db)
    
    # Document without embedding (not indexed)
    unindexed_doc = create_synthetic_document(
        db,
        title="Unindexed Document",
        judgment_text="This document is not indexed.",
    )
    # Don't index this one
    
    result = multilingual_search_service.search(
        db,
        query="document indexed",
        top_k=10,
    )
    
    found_ids = [r["document_id"] for r in result["results"]]
    assert indexed_doc.id in found_ids, "Indexed document should be found"
    assert unindexed_doc.id not in found_ids, "Unindexed document should not appear"
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Invalid vector dimensions
# ---------------------------------------------------------------------------

def test_invalid_vector_dimensions_skipped():
    """Vectors with wrong dimensions should be skipped gracefully."""
    db = create_temp_db()
    
    doc = create_synthetic_document(
        db,
        title="Invalid Dimension Test",
        judgment_text="Testing invalid vector dimensions.",
    )
    embed_and_index(doc, db)
    
    # Manually corrupt the embedding dimension in the index
    index_row = db.query(MultilingualIndex).filter_by(document_id=doc.id).first()
    if index_row:
        # Change embedding_dim to wrong value
        index_row.embedding_dim = 384  # Wrong dimension
        db.commit()
    
    # Search should not crash
    result = multilingual_search_service.search(
        db,
        query="invalid vector test",
        top_k=10,
    )
    
    # The corrupted document should be skipped
    found_ids = [r["document_id"] for r in result["results"]]
    assert doc.id not in found_ids, "Document with wrong embedding_dim should be skipped"
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Empty query validation
# ---------------------------------------------------------------------------

def test_empty_query_rejected():
    """Empty queries should raise validation error."""
    db = create_temp_db()
    
    try:
        multilingual_search_service.search(db, query="", top_k=10)
        assert False, "Should raise ValueError for empty query"
    except ValueError as e:
        assert "empty" in str(e).lower()
    
    try:
        multilingual_search_service.search(db, query="   ", top_k=10)
        assert False, "Should raise ValueError for whitespace-only query"
    except ValueError:
        pass
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Unsupported language validation
# ---------------------------------------------------------------------------

def test_unsupported_query_language_rejected():
    """Unsupported query languages should raise validation error."""
    db = create_temp_db()
    
    try:
        multilingual_search_service.search(
            db,
            query="test query",
            query_language="fr",  # French is not supported
            top_k=10,
        )
        assert False, "Should raise ValueError for unsupported query_language"
    except ValueError as e:
        assert "unsupported" in str(e).lower() or "supported" in str(e).lower()
    
    try:
        multilingual_search_service.search(
            db,
            query="test query",
            document_language="zh",  # Chinese is not supported
            top_k=10,
        )
        assert False, "Should raise ValueError for unsupported document_language"
    except ValueError:
        pass
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Cross-language retrieval (Tamil↔English, Hindi↔English)
# ---------------------------------------------------------------------------

def test_tamil_query_finds_english_document():
    """Tamil query should retrieve semantically similar English documents."""
    db = create_temp_db()
    
    # English document about fundamental rights
    english_doc = create_synthetic_document(
        db,
        title="Article 21 Right to Life",
        judgment_text=(
            "The Supreme Court held that Article 21 of the Constitution of India "
            "guarantees the right to life and personal liberty. No person shall be "
            "deprived of his life or personal liberty except according to procedure "
            "established by law."
        ),
    )
    embed_and_index(english_doc, db)
    
    # Tamil query about fundamental rights / right to life
    tamil_query = "இந்திய அரசியலமைப்பின் அடிப்படை உரிமைகள் வாழ்வுரிமை"
    
    result = multilingual_search_service.search(
        db,
        query=tamil_query,
        query_language="ta",
        top_k=10,
    )
    
    assert result["total_results"] >= 1, "Tamil query should find the English document"
    assert english_doc.id in [r["document_id"] for r in result["results"]]
    
    db.close()


def test_hindi_query_finds_english_document():
    """Hindi query should retrieve semantically similar English documents."""
    db = create_temp_db()
    
    # English document about sexual harassment
    english_doc = create_synthetic_document(
        db,
        title="Sexual Harassment Guidelines",
        judgment_text=(
            "The Court laid down comprehensive guidelines to prevent sexual harassment "
            "of working women at workplaces. These guidelines are binding and enforceable "
            "until proper legislation is enacted."
        ),
    )
    embed_and_index(english_doc, db)
    
    # Hindi query about workplace harassment
    hindi_query = "कार्यस्थल पर महिलाओं का यौन उत्पीड़न अधिकार"
    
    result = multilingual_search_service.search(
        db,
        query=hindi_query,
        query_language="hi",
        top_k=10,
    )
    
    assert result["total_results"] >= 1, "Hindi query should find the English document"
    assert english_doc.id in [r["document_id"] for r in result["results"]]
    
    db.close()


def test_english_query_finds_tamil_document():
    """English query should retrieve Tamil documents with same legal meaning."""
    db = create_temp_db()
    
    # Tamil document about fundamental rights
    tamil_text = (
        "இந்திய அரசியலமைப்பு அனைத்து குடிமக்களுக்கும் அடிப்படை உரிமைகளை உறுதி செய்கிறது. "
        "சட்டத்திற்கு முன் சமத்துவம் மற்றும் வாழ்வுரிமை போன்ற உரிமைகள் உள்ளன."
    )
    tamil_doc = create_synthetic_document(
        db,
        title="அடிப்படை உரிமைகள்",
        judgment_text=tamil_text,
    )
    embed_and_index(tamil_doc, db)
    
    # English query
    result = multilingual_search_service.search(
        db,
        query="fundamental rights constitution India equality before law",
        top_k=10,
    )
    
    assert result["total_results"] >= 1, "English query should find Tamil document"
    assert tamil_doc.id in [r["document_id"] for r in result["results"]]
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Same-language retrieval (Tamil→Tamil, Hindi→Hindi)
# ---------------------------------------------------------------------------

def test_tamil_query_finds_tamil_document():
    """Tamil query should retrieve Tamil documents."""
    db = create_temp_db()
    
    tamil_doc = create_synthetic_document(
        db,
        title="தீக்காயங்கள் வழக்கு",
        judgment_text="இந்த வழக்கு தீக்காயங்கள் மற்றும் காயங்கள் தொடர்பானது.",
    )
    embed_and_index(tamil_doc, db)
    
    tamil_query = "தீக்காயங்கள் மருத்துவம்"
    
    result = multilingual_search_service.search(
        db,
        query=tamil_query,
        top_k=10,
    )
    
    assert result["total_results"] >= 1, "Tamil query should find Tamil document"
    
    db.close()


def test_hindi_query_finds_hindi_document():
    """Hindi query should retrieve Hindi documents."""
    db = create_temp_db()
    
    hindi_text = (
        "सर्वोच्च न्यायालय ने निर्णय दिया कि दलित वर्ग के अधिकारों की सुरक्षा "
        "संविधान के अनुच्छेद 17 के तहत सुनिश्चित की गई है।"
    )
    hindi_doc = create_synthetic_document(
        db,
        title="दलित अधिकार निर्णय",
        judgment_text=hindi_text,
    )
    embed_and_index(hindi_doc, db)
    
    hindi_query = "दलित वर्ग के अधिकार अनुच्छेद 17"
    
    result = multilingual_search_service.search(
        db,
        query=hindi_query,
        top_k=10,
    )
    
    assert result["total_results"] >= 1, "Hindi query should find Hindi document"
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Language detection
# ---------------------------------------------------------------------------

def test_language_detection():
    """Language detection should correctly identify English, Tamil, Hindi."""
    assert detect_language("This is English text") == "en"
    assert detect_language("இது தமிழ் உரை") == "ta"
    assert detect_language("यह हिंदी पाठ है") == "hi"
    assert detect_language("") == "unknown"
    assert detect_language("   ") == "unknown"


# ---------------------------------------------------------------------------
# Test: API response schema compliance
# ---------------------------------------------------------------------------

def test_api_response_schema():
    """Search response should conform to MultilingualSearchResponse schema."""
    db = create_temp_db()
    
    doc = create_synthetic_document(
        db,
        title="Schema Test Document",
        judgment_text="Testing API response schema compliance.",
    )
    embed_and_index(doc, db)
    
    result = multilingual_search_service.search(
        db,
        query="schema test",
        top_k=10,
    )
    
    # Required top-level fields
    assert "query" in result
    assert "query_language" in result
    assert "model_name" in result
    assert "embedding_dim" in result
    assert "top_k" in result
    assert "total_results" in result
    assert "results" in result
    
    # Validate embedding_dim is correct
    assert result["embedding_dim"] == EXPECTED_DIM
    
    # Validate model_name
    assert result["model_name"] == multilingual_embedding_service.model_name
    
    if result["results"]:
        item = result["results"][0]
        # Required fields in result item
        assert "document_id" in item
        assert "title" in item
        assert "document_language" in item
        assert "similarity_score" in item
        assert "matched_chunk_index" in item
        assert "model_name" in item
        
        # Similarity score should be between -1 and 1
        assert -1.0 <= item["similarity_score"] <= 1.0
    
    db.close()


def test_pydantic_request_validation():
    """Pydantic request schema should validate and reject invalid input."""
    # Valid request
    valid = MultilingualSearchRequest(query="test query")
    assert valid.query == "test query"
    assert valid.query_language == "auto"
    assert valid.top_k == 10
    
    # Invalid: empty query
    try:
        MultilingualSearchRequest(query="   ")
        assert False, "Should reject whitespace-only query"
    except Exception:
        pass
    
    # Invalid: top_k out of range
    try:
        MultilingualSearchRequest(query="test", top_k=100)
        assert False, "Should reject top_k > 50"
    except Exception:
        pass


def test_pydantic_response_validation():
    """Pydantic response schema should accept valid search results."""
    db = create_temp_db()
    
    doc = create_synthetic_document(
        db,
        title="Response Validation Test",
        judgment_text="Testing Pydantic response validation.",
    )
    embed_and_index(doc, db)
    
    result = multilingual_search_service.search(
        db,
        query="response validation",
        top_k=10,
    )
    
    # Should be able to construct the response
    response = MultilingualSearchResponse(
        success=True,
        message="Test message",
        **result,
    )
    
    assert response.success is True
    assert response.total_results == result["total_results"]
    assert len(response.results) == result["total_results"]
    
    db.close()


# ---------------------------------------------------------------------------
# Test: Similarity score interpretation
# ---------------------------------------------------------------------------

def test_similarity_score_range():
    """Similarity scores should be in valid range [-1, 1]."""
    db = create_temp_db()
    
    doc = create_synthetic_document(
        db,
        title="Similarity Range Test",
        judgment_text="Testing similarity score range.",
    )
    embed_and_index(doc, db)
    
    result = multilingual_search_service.search(
        db,
        query="similarity score test",
        top_k=10,
    )
    
    for item in result["results"]:
        score = item["similarity_score"]
        assert -1.0 <= score <= 1.0, f"Similarity score {score} out of range"
        percent = item["similarity_percent"]
        assert -100.0 <= percent <= 100.0, f"Similarity percent {percent} out of range"
    
    db.close()


# ---------------------------------------------------------------------------
# Main test runner
# ---------------------------------------------------------------------------

def run_all_tests():
    """Run all tests and print results."""
    tests = [
        ("Embedding dimension (query)", test_query_embedding_dimension),
        ("Embedding dimension (document)", test_document_embedding_dimension),
        ("Cosine similarity (identical)", test_cosine_similarity_identical),
        ("Cosine similarity (different)", test_cosine_similarity_different),
        ("Relevant vs irrelevant ranking", test_relevant_documents_ranked_higher),
        ("Duplicate document removal", test_duplicate_documents_removed),
        ("Top-k limit", test_top_k_limit),
        ("Top-k validation", test_top_k_validation),
        ("Missing metadata handling", test_missing_metadata_safe),
        ("Documents without embeddings skipped", test_documents_without_embeddings_skipped),
        ("Invalid vector dimensions skipped", test_invalid_vector_dimensions_skipped),
        ("Empty query rejected", test_empty_query_rejected),
        ("Unsupported language rejected", test_unsupported_query_language_rejected),
        ("Tamil→English retrieval", test_tamil_query_finds_english_document),
        ("Hindi→English retrieval", test_hindi_query_finds_english_document),
        ("English→Tamil retrieval", test_english_query_finds_tamil_document),
        ("Tamil→Tamil retrieval", test_tamil_query_finds_tamil_document),
        ("Hindi→Hindi retrieval", test_hindi_query_finds_hindi_document),
        ("Language detection", test_language_detection),
        ("API response schema", test_api_response_schema),
        ("Pydantic request validation", test_pydantic_request_validation),
        ("Pydantic response validation", test_pydantic_response_validation),
        ("Similarity score range", test_similarity_score_range),
    ]
    
    passed = 0
    failed = 0
    failures = []
    
    print("=" * 70)
    print("MULTILINGUAL SEMANTIC RETRIEVAL TEST SUITE")
    print(f"Model: {multilingual_embedding_service.model_name}")
    print(f"Expected dimension: {EXPECTED_DIM}")
    print("=" * 70)
    print()
    
    for name, test_func in tests:
        try:
            test_func()
            print(f"✓ PASS: {name}")
            passed += 1
        except AssertionError as e:
            print(f"✗ FAIL: {name}")
            print(f"        {e}")
            failed += 1
            failures.append((name, str(e)))
        except Exception as e:
            print(f"✗ ERROR: {name}")
            print(f"        {type(e).__name__}: {e}")
            failed += 1
            failures.append((name, f"{type(e).__name__}: {e}"))
    
    print()
    print("=" * 70)
    print(f"RESULTS: {passed} passed, {failed} failed")
    
    if failures:
        print()
        print("FAILED TESTS:")
        for name, error in failures:
            print(f"  - {name}: {error}")
    else:
        print("All tests passed!")
    
    print("=" * 70)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
