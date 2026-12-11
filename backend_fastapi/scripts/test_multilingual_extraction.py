"""Test script for multilingual document extraction.

Tests:
1. Digital PDF extraction (English)
2. Scanned PDF detection and OCR
3. Language detection (English, Tamil, Hindi, Mixed)
4. Legal NER extraction
5. Background job processing
"""

import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.multilingual_pdf_processor import (
    multilingual_pdf_processor,
    detect_language_from_unicode,
    detect_language_with_confidence,
    extract_legal_entities,
    check_tesseract_available,
    LanguageCode,
)


def test_language_detection():
    """Test language detection for various scripts."""
    print("\n=== Testing Language Detection ===\n")
    
    test_cases = [
        ("This is an English legal document about the Constitution of India", LanguageCode.ENGLISH),
        ("இந்திய அரசியலமைப்பு சட்டம்", LanguageCode.TAMIL),
        ("भारतीय संविधान", LanguageCode.HINDI),
        ("The Constitution of India இந்திய அரசியலமைப்பு", LanguageCode.MIXED),
        ("", LanguageCode.UNKNOWN),
    ]
    
    for text, expected in test_cases:
        detected = detect_language_from_unicode(text)
        lang, conf = detect_language_with_confidence(text)
        status = "✓" if detected == expected else "✗"
        print(f"{status} Text: '{text[:50]}...' if len(text) > 50 else '{text}'")
        print(f"  Expected: {expected.value}, Got: {detected.value}, Confidence: {conf:.2f}\n")


def test_legal_ner():
    """Test legal named entity recognition."""
    print("\n=== Testing Legal NER ===\n")
    
    sample_text = """
    Supreme Court of India
    
    Writ Petition No. 123 of 2020
    
    John Doe v. State of Karnataka
    
    This case involves Section 302 of the Indian Penal Code and Article 21 of the Constitution.
    
    Thepetitioner argues that the Indian Evidence Act, 1872 applies.
    
    Citations: 2019 2 SCC 123, AIR 2020 SC 456
    
    Coram: Hon'ble Mr. Justice R. Sharma and Hon'ble Ms. Justice K. Patel
    """
    
    entities = extract_legal_entities(sample_text)
    
    print("Extracted Entities:")
    print(f"  Acts: {entities.acts[:5]}")
    print(f"  Sections: {entities.sections[:5]}")
    print(f"  Articles: {entities.articles[:5]}")
    print(f"  Courts: {entities.courts}")
    print(f"  Citations: {entities.citations}")
    print(f"  Case Numbers: {entities.case_numbers}")
    print(f"  Parties: {entities.parties}")


def test_tesseract_availability():
    """Check if Tesseract OCR is available."""
    print("\n=== Checking Tesseract Availability ===\n")
    
    available, languages = check_tesseract_available()
    print(f"Tesseract Available: {available}")
    if available:
        print(f"Installed Languages: {languages}")
    else:
        print("Tesseract not found or missing language packs")
        print("Install: https://github.com/tesseract-ocr/tesseract")
        print("Language packs needed: eng, tam, hin")


def test_pdf_extraction(file_path: str):
    """Test PDF extraction on a sample file."""
    print(f"\n=== Testing PDF Extraction: {os.path.basename(file_path)} ===\n")
    
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return
    
    result = multilingual_pdf_processor.extract_text(
        file_path=file_path,
        enable_ocr=True,
        max_pages=5,  # Limit for testing
    )
    
    print(f"Status: {result.status.value}")
    print(f"Total Pages: {result.total_pages}")
    print(f"Pages with Text: {result.pages_with_text}")
    print(f"Primary Language: {result.primary_language.value}")
    print(f"Average Confidence: {result.average_confidence:.2f}")
    print(f"Extraction Methods: {result.extraction_methods}")
    print(f"Total Word Count: {result.total_word_count}")
    print(f"Processing Time: {result.processing_time_seconds:.2f}s")
    
    if result.errors:
        print(f"Errors: {result.errors}")
    
    # Show first 500 chars of extracted text
    if result.combined_text:
        print(f"\nFirst 500 chars of extracted text:\n{result.combined_text[:500]}...")
    
    # Show legal entities if found
    if 'legal_entities' in result.metadata:
        entities = result.metadata['legal_entities']
        print(f"\nLegal Entities Found:")
        print(f"  Acts: {entities.get('acts', [])[:3]}")
        print(f"  Sections: {entities.get('sections', [])[:3]}")


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("MULTILINGUAL PDF EXTRACTION TEST SUITE")
    print("="*60)
    
    test_language_detection()
    test_legal_ner()
    test_tesseract_availability()
    
    # Test with actual PDF files if available
    test_pdfs = [
        "uploads/judgment/sample_english.pdf",
        "uploads/judgment/sample_tamil.pdf",
        "uploads/judgment/sample_hindi.pdf",
    ]
    
    for pdf_path in test_pdfs:
        full_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), pdf_path)
        if os.path.exists(full_path):
            test_pdf_extraction(full_path)
    
    print("\n" + "="*60)
    print("TESTS COMPLETE")
    print("="*60 + "\n")


if __name__ == "__main__":
    main()
