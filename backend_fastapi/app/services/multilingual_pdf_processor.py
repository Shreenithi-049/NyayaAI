"""
Multilingual Legal Document Text Extraction Service

Handles:
- Digital PDF extraction via PyMuPDF
- Scanned PDF detection via text density analysis
- Tesseract OCR fallback with Tamil and Hindi language support
- Page-level extraction quality checks
- Language detection (English, Tamil, Hindi, Mixed, Unknown)
- Legal Named Entity Recognition (Acts, Sections, Articles, Courts, Citations)
- Preservation of page boundaries and extraction metadata
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
from loguru import logger

try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False

try:
    from lxml import html as lxml_html
    LXML_AVAILABLE = True
except ImportError:
    LXML_AVAILABLE = False

# OCR imports (optional - graceful degradation if not installed)
try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    pytesseract = None  # type: ignore
    try:
        from PIL import Image
    except ImportError:
        Image = None  # type: ignore
    OCR_AVAILABLE = False
    logger.debug("External OCR unavailable, checking local PyMuPDF language packs")

from app.services.extraction_quality_validator import (
    extraction_quality_validator,
    QualityLevel,
)

# Language detection
try:
    from langdetect import detect as langdetect_detect, DetectorFactory

    # Make langdetect deterministic
    DetectorFactory.seed = 42
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False


# ---------------------------------------------------------------------------
# Enums and Data Classes
# ---------------------------------------------------------------------------

class LanguageCode(str, Enum):
    """Supported languages for legal documents."""
    ENGLISH = "en"
    TAMIL = "ta"
    HINDI = "hi"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class ExtractionMethod(str, Enum):
    """How text was extracted from a page."""
    DIGITAL = "digital"  # PyMuPDF extractable text
    OCR = "ocr"  # Tesseract OCR
    NONE = "none"  # No text available


class ProcessingStatus(str, Enum):
    """Overall document processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"  # Some pages succeeded, some failed


@dataclass
class PageExtractionResult:
    """Result of extracting text from a single page."""
    page_number: int
    text: str
    method: ExtractionMethod
    language: LanguageCode
    confidence: float  # 0.0 to 1.0
    ocr_languages: list[str] = field(default_factory=list)
    char_count: int = 0
    word_count: int = 0
    error: Optional[str] = None
    digital_text: str = ""
    ocr_text: str = ""
    ocr_confidence: Optional[float] = None
    ocr_retried: bool = False
    quality_level: str = "unknown"
    quality_issues: list[str] = field(default_factory=list)

    def __post_init__(self):
        self.char_count = len(self.text)
        self.word_count = len(self.text.split()) if self.text.strip() else 0

    def to_meta_dict(self) -> dict:
        return {
            "page_number": self.page_number,
            "method": self.method.value,
            "language": self.language.value,
            "confidence": round(self.confidence, 3),
            "char_count": self.char_count,
            "word_count": self.word_count,
            "ocr_languages": self.ocr_languages,
            "ocr_confidence": round(self.ocr_confidence, 3) if self.ocr_confidence is not None else None,
            "ocr_retried": self.ocr_retried,
            "quality_level": self.quality_level,
            "quality_issues": self.quality_issues,
            "error": self.error,
        }


@dataclass
class DocumentExtractionResult:
    """Result of extracting text from an entire document."""
    file_path: str
    pages: list[PageExtractionResult]
    combined_text: str
    primary_language: LanguageCode
    detected_languages: dict[str, int]  # language_code -> page_count
    extraction_methods: dict[str, int]  # method -> page_count
    total_pages: int
    pages_with_text: int
    total_char_count: int
    total_word_count: int
    average_confidence: float
    processing_time_seconds: float
    status: ProcessingStatus
    errors: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    file_hash: Optional[str] = None
    ocr_status: str = "not_needed"
    ocr_confidence: Optional[float] = None
    quality_level: str = "unknown"

    def to_dict(self) -> dict:
        """Serialize to dictionary for JSON storage."""
        return {
            "file_path": self.file_path,
            "file_hash": self.file_hash,
            "total_pages": self.total_pages,
            "pages_with_text": self.pages_with_text,
            "total_char_count": self.total_char_count,
            "total_word_count": self.total_word_count,
            "primary_language": self.primary_language.value,
            "detected_languages": self.detected_languages,
            "extraction_methods": self.extraction_methods,
            "average_confidence": round(self.average_confidence, 3),
            "ocr_status": self.ocr_status,
            "ocr_confidence": round(self.ocr_confidence, 3) if self.ocr_confidence is not None else None,
            "quality_level": self.quality_level,
            "processing_time_seconds": round(self.processing_time_seconds, 3),
            "status": self.status.value,
            "errors": self.errors,
            "pages": [p.to_meta_dict() for p in self.pages],
            "metadata": self.metadata,
        }


def compute_file_hash(file_path: str) -> str:
    """Compute SHA-256 hex digest of a file on disk."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _strip_html_safe(raw: str) -> str:
    """Strip HTML tags safely without requiring BeautifulSoup."""
    if not raw:
        return ""
    if BS4_AVAILABLE:
        return BeautifulSoup(raw, "lxml" if LXML_AVAILABLE else "html.parser").get_text()
    if LXML_AVAILABLE:
        try:
            return lxml_html.fromstring(raw).text_content()
        except Exception:
            pass
    return re.sub(r"<[^>]+>", " ", html.unescape(raw))


# ---------------------------------------------------------------------------
# Language Detection
# ---------------------------------------------------------------------------

# Unicode script ranges for primary language detection
_TAMIL_RANGE = (0x0B80, 0x0BFF)
_DEVANAGARI_RANGE = (0x0900, 0x097F)
_SCRIPT_THRESHOLD = 0.10  # 10% of characters in a script triggers classification


def detect_language_from_unicode(text: str) -> LanguageCode:
    """
    Detect language based on Unicode script ranges.
    Fast and works for any text length, including mixed content.
    """
    if not text or not text.strip():
        return LanguageCode.UNKNOWN

    # Count non-whitespace characters
    non_ws_chars = [c for c in text if not c.isspace()]
    if not non_ws_chars:
        return LanguageCode.UNKNOWN

    total = len(non_ws_chars)

    # Count Tamil and Devanagari characters
    tamil_count = sum(
        1 for c in non_ws_chars
        if _TAMIL_RANGE[0] <= ord(c) <= _TAMIL_RANGE[1]
    )
    deva_count = sum(
        1 for c in non_ws_chars
        if _DEVANAGARI_RANGE[0] <= ord(c) <= _DEVANAGARI_RANGE[1]
    )

    tamil_ratio = tamil_count / total
    deva_ratio = deva_count / total

    # Both scripts significant = mixed
    if tamil_ratio > _SCRIPT_THRESHOLD and deva_ratio > _SCRIPT_THRESHOLD:
        return LanguageCode.MIXED

    # Dominant Tamil
    if tamil_ratio > _SCRIPT_THRESHOLD:
        return LanguageCode.TAMIL

    # Dominant Hindi (Devanagari)
    if deva_ratio > _SCRIPT_THRESHOLD:
        return LanguageCode.HINDI

    # Default to English for Latin script
    return LanguageCode.ENGLISH


def detect_language_with_confidence(text: str) -> tuple[LanguageCode, float]:
    """
    Detect language with confidence score.
    Uses langdetect for confidence, falls back to Unicode detection.
    Returns (language_code, confidence).
    """
    if not text or len(text.strip()) < 10:
        return detect_language_from_unicode(text), 0.0

    # Primary detection via Unicode scripts
    unicode_lang = detect_language_from_unicode(text)

    # Enhanced detection via langdetect (if available and text is sufficient)
    if LANGDETECT_AVAILABLE and len(text.strip()) >= 50:
        try:
            detected = langdetect_detect(text)
            # Map langdetect codes to our LanguageCode
            lang_map = {
                'en': LanguageCode.ENGLISH,
                'ta': LanguageCode.TAMIL,
                'hi': LanguageCode.HINDI,
            }
            ld_lang = lang_map.get(detected, LanguageCode.UNKNOWN)

            # If both methods agree, high confidence
            if unicode_lang == ld_lang or unicode_lang == LanguageCode.ENGLISH:
                return unicode_lang, 0.9

            # If they disagree, prefer langdetect but lower confidence
            if ld_lang != LanguageCode.UNKNOWN:
                return ld_lang, 0.7

        except Exception:
            pass  # Fall through to Unicode result

    # Calculate confidence based on script dominance
    non_ws = [c for c in text if not c.isspace()]
    if not non_ws:
        return unicode_lang, 0.0

    script_chars = sum(
        1 for c in non_ws
        if _TAMIL_RANGE[0] <= ord(c) <= _TAMIL_RANGE[1]
        or _DEVANAGARI_RANGE[0] <= ord(c) <= _DEVANAGARI_RANGE[1]
    )

    # Higher confidence if script chars dominate for Tamil/Hindi
    if unicode_lang in (LanguageCode.TAMIL, LanguageCode.HINDI):
        confidence = min(0.95, (script_chars / len(non_ws)) + 0.3)
    else:
        # English is default, moderate confidence
        confidence = 0.7 if script_chars / len(non_ws) < 0.05 else 0.5

    return unicode_lang, confidence


# ---------------------------------------------------------------------------
# Tesseract OCR Language Selection
# ---------------------------------------------------------------------------

def get_tesseract_languages_for_page(text_sample: str) -> list[str]:
    """
    Determine which Tesseract language packs to use based on detected scripts.
    Returns list of language codes for Tesseract's `-l` flag.
    """
    if not text_sample:
        return ['eng']  # Default to English

    lang = detect_language_from_unicode(text_sample[:1000])  # Sample first 1000 chars

    lang_map = {
        LanguageCode.ENGLISH: ['eng'],
        LanguageCode.TAMIL: ['tam', 'eng'],  # Include English for mixed docs
        LanguageCode.HINDI: ['hin', 'eng'],
        LanguageCode.MIXED: ['eng', 'tam', 'hin'],  # Try all
        LanguageCode.UNKNOWN: ['eng'],
    }

    return lang_map.get(lang, ['eng'])


def check_tesseract_available() -> tuple[bool, list[str]]:
    """
    Check if Tesseract is installed and has required language packs.
    Returns (is_available, installed_languages).
    """
    if not OCR_AVAILABLE:
        return False, []

    try:
        # Find tesseract executable
        tesseract_cmd = shutil.which('tesseract')
        if not tesseract_cmd:
            logger.warning("Tesseract executable not found in PATH")
            return False, []

        # Get installed languages
        result = subprocess.run(
            [tesseract_cmd, '--list-langs'],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode != 0:
            return False, []

        installed = [
            line.strip()
            for line in result.stdout.split('\n')[1:]  # Skip header
            if line.strip()
        ]

        required = {'eng', 'tam', 'hin'}
        available = required & set(installed)

        if not available:
            logger.warning(
                f"None of the required Tesseract languages installed. "
                f"Required: {required}, Available: {set(installed)}"
            )
            return False, []

        logger.info(f"Tesseract available with languages: {sorted(available)}")
        return True, sorted(available)

    except Exception as e:
        logger.error(f"Error checking Tesseract availability: {e}")
        return False, []


# ---------------------------------------------------------------------------
# Legal Named Entity Recognition (Rule-Based)
# ---------------------------------------------------------------------------

@dataclass
class LegalEntities:
    """Extracted legal named entities."""
    acts: list[str] = field(default_factory=list)
    sections: list[str] = field(default_factory=list)
    articles: list[str] = field(default_factory=list)
    courts: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    case_numbers: list[str] = field(default_factory=list)
    parties: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "acts": list(set(self.acts)),
            "sections": list(set(self.sections)),
            "articles": list(set(self.articles)),
            "courts": list(set(self.courts)),
            "citations": list(set(self.citations)),
            "case_numbers": list(set(self.case_numbers)),
            "parties": list(set(self.parties)),
        }


# Legal NER patterns (English-focused with some Tamil/Hindi support)
_LEGAL_PATTERNS = {
    # Indian Acts - English
    'acts': [
        r'(?:the\s+)?([A-Z][A-Za-z\s]+Act,?\s*\d{4})',
        r'(?:the\s+)?([A-Z][A-Za-z\s]+Act)',
        r'(Indian\s+Penal\s+Code)',
        r'(Code\s+of\s+Criminal\s+Procedure)',
        r'(Constitution\s+of\s+India)',
        r'(Civil\s+Procedure\s+Code)',
        r'(Code\s+of\s+Civil\s+Procedure)',
        # Tamil act names (transliterated)
        r'(\d{4}\s+சட்டம்)',
        r'(இந்திய\s+தண்டனைச்\s+சட்டம்)',
    ],
    # Sections
    'sections': [
        r'[Ss]ection\s+(\d+[A-Za-z]*(?:\s*\(\d+\))?)',
        r'[Ss]ecs?[.:]\s*(\d+[A-Za-z]*)',
        r' Section\s+(\d+[A-Za-z]*)',
        # Tamil
        r'பிரிவு\s+(\d+)',
    ],
    # Articles (Constitution)
    'articles': [
        r'[Aa]rticle\s+(\d+[A-Za-z]*)',
        r'[Aa]rt\.?\s*(\d+[A-Za-z]*)',
    ],
    # Courts
    'courts': [
        r'(Supreme\s+Court\s+of\s+India)',
        r'(High\s+Court\s+of\s+[A-Za-z]+)',
        r'(Delhi\s+High\s+Court)',
        r'(Bombay\s+High\s+Court)',
        r'(Madras\s+High\s+Court)',
        r'(Calcutta\s+High\s+Court)',
        r'(Karnataka\s+High\s+Court)',
        r'(Allahabad\s+High\s+Court)',
        r'(High\s+Court)',
        r'(District\s+Court)',
        r'(Sessions\s+Court)',
        r'(Family\s+Court)',
        # Tamil
        r'(உயர்நீதிமன்றம்)',
        r'(மாவட்ட\s+நீதிமன்றம்)',
    ],
    # Citations
    'citations': [
        r'(\d{4})\s*(\d+)\s*([A-Z]+)\s*(\d+)',  # 2019 2 SCC 123
        r'(\d{4})\s*\(?\d+\)?\s*([A-Z\.]+)\s*(\d+)',  # 2019 (2) SCC 123
        r'((?:AIR|SCC|SCR|SCALE|SCJ|MLJ)\s*\d{4}\s*[A-Z]*\s*\d+)',
    ],
    # Case numbers
    'case_numbers': [
        r'(?:[Cc]ase\s+)?(?:[Nn]o\.?\s*)?([A-Z]?\d+/\d{4})',
        r'(Writ\s+Petition\s+(?:[Nn]o\.?\s*)?[A-Z]?\d+/\d{4})',
        r'(Criminal\s+Appeal\s+(?:[Nn]o\.?\s*)?\d+/\d{4})',
        r'(Civil\s+Appeal\s+(?:[Nn]o\.?\s*)?\d+/\d{4})',
        r'(SLP\s+(?:[Cc]ivil|[Cc]riminal)?\s*\d+/\d{4})',
    ],
    # Parties (basic pattern - "X v. Y" or "X vs Y" or "X versus Y")
    'parties': [
        r'([A-Z][A-Za-z\s]+)\s+[vV](?:ersus|s)?\.?\s+([A-Z][A-Za-z\s]+)',
    ],
}


def extract_legal_entities(text: str) -> LegalEntities:
    """
    Extract legal named entities using rule-based patterns.
    Never fails - returns empty entities on error.
    """
    entities = LegalEntities()

    if not text or not text.strip():
        return entities

    try:
        # Extract acts
        for pattern in _LEGAL_PATTERNS['acts']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities.acts.extend([m.strip() for m in matches if m.strip()])

        # Extract sections
        for pattern in _LEGAL_PATTERNS['sections']:
            matches = re.findall(pattern, text)
            entities.sections.extend([f"Section {m}" for m in matches if m.strip()])

        # Extract articles
        for pattern in _LEGAL_PATTERNS['articles']:
            matches = re.findall(pattern, text)
            entities.articles.extend([f"Article {m}" for m in matches if m.strip()])

        # Extract courts
        for pattern in _LEGAL_PATTERNS['courts']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities.courts.extend([m.strip() for m in matches if m.strip()])

        # Extract citations
        for pattern in _LEGAL_PATTERNS['citations']:
            matches = re.findall(pattern, text)
            for match in matches:
                if isinstance(match, tuple):
                    entities.citations.append(' '.join(match))
                else:
                    entities.citations.append(match)

        # Extract case numbers
        for pattern in _LEGAL_PATTERNS['case_numbers']:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities.case_numbers.extend([m.strip() for m in matches if m.strip()])

        # Extract parties
        for pattern in _LEGAL_PATTERNS['parties']:
            matches = re.findall(pattern, text)
            for plaintiff, defendant in matches:
                entities.parties.append(f"{plaintiff.strip()} v. {defendant.strip()}")

    except Exception as e:
        logger.error(f"Legal NER failed: {e}")

    return entities


# ---------------------------------------------------------------------------
# Core PDF Processor
# ---------------------------------------------------------------------------

def clean_digital_text(text):
    """Rejoin dependent vowel marks separated from their letter by PDF glyph runs."""
    return re.sub(
        r"(?<=[\u0b85-\u0bb9\u0904-\u0939])[ \t]*\r?\n[ \t]*(?=[\u0bbe-\u0bcd\u093c-\u094d])",
        "", text.strip())


class MultilingualPDFProcessor:
    """
    Multilingual legal document text extraction with OCR fallback.

    Features:
    - Page-level text density analysis
    - Tesseract OCR with Tamil/Hindi support
    - Language detection with confidence scores
    - Legal NER extraction
    - Page boundary preservation
    - Graceful handling of corrupted/encrypted PDFs
    """

    # Minimum characters per page to consider it "digitally extractable"
    MIN_DIGITAL_CHARS = 50

    # Minimum words per page for "quality" extraction
    MIN_QUALITY_WORDS = 20

    def __init__(self):
        self._tesseract_available = False
        self._installed_languages = []
        self._check_ocr_availability()

    def _check_ocr_availability(self):
        """Check Tesseract installation on initialization."""
        self._tesseract_available, self._installed_languages = check_tesseract_available()
        self._local_tessdata = None
        if not self._tesseract_available:
            folder = Path(__file__).resolve().parents[2]/"module2_local"/"tessdata"
            mixed = folder.with_name("tessdata_best")
            if all((mixed / (lang + ".traineddata")).is_file() for lang in ("eng","tam","hin")):
                folder = mixed
            packs = [lang for lang in ("eng","tam","hin") if (folder/(lang+".traineddata")).is_file()]
            if packs and hasattr(fitz.Page,"get_textpage_ocr"):
                self._local_tessdata = str(folder)
                self._installed_languages = packs
                self._tesseract_available = True

    def extract_text(
        self,
        file_path: str,
        enable_ocr: bool = True,
        ocr_dpi: int = 300,
        max_pages: Optional[int] = None,
    ) -> DocumentExtractionResult:
        """
        Extract text from a PDF document with OCR fallback.

        Args:
            file_path: Path to the PDF file
            enable_ocr: Whether to use OCR for scanned pages
            ocr_dpi: DPI for OCR rendering (higher = better quality, slower)
            max_pages: Maximum pages to process (None = all)

        Returns:
            DocumentExtractionResult with page-level details
        """
        import time
        start_time = time.time()

        result = DocumentExtractionResult(
            file_path=file_path,
            pages=[],
            combined_text="",
            primary_language=LanguageCode.UNKNOWN,
            detected_languages={},
            extraction_methods={},
            total_pages=0,
            pages_with_text=0,
            total_char_count=0,
            total_word_count=0,
            average_confidence=0.0,
            processing_time_seconds=0.0,
            status=ProcessingStatus.PENDING,
            errors=[],
            metadata={},
        )

        # Validate file exists
        if not os.path.isfile(file_path):
            result.status = ProcessingStatus.FAILED
            result.errors.append(f"File not found: {file_path}")
            result.processing_time_seconds = time.time() - start_time
            return result

        # Validate PDF
        if not file_path.lower().endswith('.pdf'):
            result.status = ProcessingStatus.FAILED
            result.errors.append("Only PDF files are supported")
            result.processing_time_seconds = time.time() - start_time
            return result

        try:
            result.file_hash = compute_file_hash(file_path)
            result.status = ProcessingStatus.PROCESSING

            # Open PDF with PyMuPDF
            doc = fitz.open(file_path)
            result.total_pages = len(doc)

            if result.total_pages == 0:
                doc.close()
                result.status = ProcessingStatus.FAILED
                result.quality_level = QualityLevel.FAILED.value
                result.errors.append("PDF contains 0 pages")
                result.processing_time_seconds = time.time() - start_time
                return result

            # Check if encrypted
            if doc.is_encrypted:
                result.status = ProcessingStatus.FAILED
                result.quality_level = QualityLevel.FAILED.value
                result.errors.append("PDF is encrypted and cannot be processed")
                doc.close()
                result.processing_time_seconds = time.time() - start_time
                return result

            # Limit pages if specified
            pages_to_process = min(result.total_pages, max_pages) if max_pages else result.total_pages

            all_text = []
            confidence_scores = []
            ocr_confidences = []
            page_reports = []
            language_counts: dict[str, int] = {}
            method_counts: dict[str, int] = {}
            ocr_needed_pages = 0
            ocr_failed_pages = 0

            # Process each page (isolated so one failing page never aborts the document)
            for page_idx in range(pages_to_process):
                page_num = page_idx + 1
                try:
                    page = doc[page_idx]
                    digital_text = page.get_text() or ""

                    # Clean HTML tags if present
                    if '<' in digital_text and '>' in digital_text:
                        digital_text = _strip_html_safe(digital_text)

                    digital_clean = clean_digital_text(digital_text)
                    digital_chars = len(digital_clean)
                    digital_words = len(digital_clean.split())

                    if digital_chars >= self.MIN_DIGITAL_CHARS and digital_words >= self.MIN_QUALITY_WORDS:
                        lang, conf = detect_language_with_confidence(digital_clean)
                        page_result = PageExtractionResult(
                            page_number=page_num,
                            text=digital_clean,
                            method=ExtractionMethod.DIGITAL,
                            language=lang,
                            confidence=conf,
                            digital_text=digital_clean,
                        )
                    elif enable_ocr and self._tesseract_available:
                        ocr_needed_pages += 1
                        page_result = self._ocr_page(
                            page, page_num, doc, digital_clean, ocr_dpi
                        )
                        if page_result.error and page_result.method != ExtractionMethod.OCR:
                            ocr_failed_pages += 1
                    else:
                        if not digital_clean:
                            ocr_needed_pages += 1
                            err_msg = "Insufficient text and OCR unavailable"
                            lang = LanguageCode.UNKNOWN
                            conf = 0.0
                            method = ExtractionMethod.NONE
                        else:
                            # Short digital page (e.g., signature/order/table) — still assess quality
                            lang, conf = detect_language_with_confidence(digital_clean)
                            err_msg = None
                            method = ExtractionMethod.DIGITAL
                        page_result = PageExtractionResult(
                            page_number=page_num,
                            text=digital_clean,
                            method=method,
                            language=lang,
                            confidence=conf,
                            digital_text=digital_clean,
                            error=err_msg,
                        )
                except Exception as page_exc:
                    logger.error(f"Extraction failed on page {page_num} of {file_path}: {page_exc}")
                    result.errors.append(f"Page {page_num} error: {page_exc}")
                    page_result = PageExtractionResult(
                        page_number=page_num,
                        text="",
                        method=ExtractionMethod.NONE,
                        language=LanguageCode.UNKNOWN,
                        confidence=0.0,
                        error=f"Page extraction error: {page_exc}",
                    )

                # Quality validation on extracted page
                q_report = extraction_quality_validator.assess_page(
                    page_number=page_num,
                    text=page_result.text,
                    method=page_result.method.value,
                    confidence=page_result.confidence,
                    ocr_confidence=page_result.ocr_confidence,
                    error=page_result.error,
                )
                page_result.quality_level = q_report.quality.value
                page_result.quality_issues = q_report.issues
                page_reports.append(q_report)

                method_key = page_result.method.value
                method_counts[method_key] = method_counts.get(method_key, 0) + 1
                if page_result.ocr_confidence is not None:
                    ocr_confidences.append(page_result.ocr_confidence)

                result.pages.append(page_result)
                if page_result.text.strip():
                    all_text.append(f"--- Page {page_num} ---\n{page_result.text}")
                    result.pages_with_text += 1
                    confidence_scores.append(page_result.confidence)

                    lang_code = page_result.language.value
                    language_counts[lang_code] = language_counts.get(lang_code, 0) + 1

            doc.close()

            # Combine all text preserving page boundaries
            result.combined_text = "\n\n".join(all_text)
            result.total_char_count = len(result.combined_text)
            result.total_word_count = len(result.combined_text.split())

            # Determine primary language (ignore 'unknown' if known scripts exist)
            known_langs = {k: v for k, v in language_counts.items() if k != LanguageCode.UNKNOWN.value}
            if len(known_langs) > 1 and ("ta" in known_langs or "hi" in known_langs):
                # Mixed document if multiple distinct languages across pages
                result.primary_language = (
                    LanguageCode.MIXED
                    if len(known_langs) >= 2 and min(known_langs.values()) / max(1, sum(known_langs.values())) >= 0.20
                    else LanguageCode(max(known_langs.items(), key=lambda x: x[1])[0])
                )
            elif known_langs:
                result.primary_language = LanguageCode(
                    max(known_langs.items(), key=lambda x: x[1])[0]
                )
            elif language_counts:
                result.primary_language = LanguageCode(
                    max(language_counts.items(), key=lambda x: x[1])[0]
                )
            result.detected_languages = language_counts
            result.extraction_methods = method_counts

            # Average confidence & OCR status
            result.average_confidence = (
                sum(confidence_scores) / len(confidence_scores)
                if confidence_scores else 0.0
            )
            result.ocr_confidence = (
                sum(ocr_confidences) / len(ocr_confidences)
                if ocr_confidences else None
            )

            ocr_pages_done = method_counts.get("ocr", 0)
            if ocr_needed_pages == 0:
                result.ocr_status = "not_needed"
            elif not (enable_ocr and self._tesseract_available):
                result.ocr_status = "unavailable"
            elif ocr_pages_done > 0 and ocr_failed_pages == 0:
                result.ocr_status = "completed"
            elif ocr_pages_done > 0:
                result.ocr_status = "partial"
            else:
                result.ocr_status = "failed"

            doc_quality = extraction_quality_validator.assess_document(page_reports)
            doc_quality.average_ocr_confidence = result.ocr_confidence
            result.quality_level = doc_quality.overall_quality.value
            result.metadata["quality_report"] = doc_quality.to_dict()

            # Determine final status
            if result.pages_with_text == 0:
                result.status = ProcessingStatus.FAILED
                result.errors.append("No text could be extracted from any page")
            elif result.pages_with_text < result.total_pages or any(p.error for p in result.pages):
                result.status = ProcessingStatus.PARTIAL
            else:
                result.status = ProcessingStatus.COMPLETED

            # Extract legal entities (legacy summary dict kept for backward compatibility)
            entities = extract_legal_entities(result.combined_text)
            result.metadata['legal_entities'] = entities.to_dict()

        except fitz.FileDataError as e:
            result.status = ProcessingStatus.FAILED
            result.errors.append(f"Corrupted or invalid PDF: {str(e)}")
            logger.error(f"PDF file error for {file_path}: {e}")

        except Exception as e:
            result.status = ProcessingStatus.FAILED
            result.errors.append(f"Processing error: {str(e)}")
            logger.exception(f"Unexpected error processing {file_path}: {e}")

        result.processing_time_seconds = time.time() - start_time
        return result

    def _run_tesseract_pass(
        self,
        page: fitz.Page,
        available_langs: list[str],
        dpi: int,
        psm: int = 6,
    ) -> tuple[str, float]:
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        lang_flag = "+".join(available_langs)

        ocr_text = pytesseract.image_to_string(
            img,
            lang=lang_flag,
            config=f"--psm {psm}",
        ) or ""

        ocr_data = pytesseract.image_to_data(
            img,
            lang=lang_flag,
            output_type=pytesseract.Output.DICT,
        )
        conf_values = [
            float(c) for c in ocr_data.get("conf", [])
            if str(c).lstrip("-").isdigit() and float(c) >= 0
        ]
        avg_conf = (sum(conf_values) / len(conf_values) / 100.0) if conf_values else 0.5
        return ocr_text.strip(), avg_conf

    def _ocr_page(
        self,
        page: fitz.Page,
        page_num: int,
        doc: fitz.Document,
        fallback_text: str,
        dpi: int,
    ) -> PageExtractionResult:
        """
        Perform OCR on a single page with quality assessment and single-pass retry.
        Preserves both digital fallback text and OCR text for comparison.
        """
        try:
            # Image-only pages have no script hint. Use all installed local packs.
            ocr_langs = (get_tesseract_languages_for_page(fallback_text)
                         if fallback_text.strip() else ["eng","tam","hin"])
            available_langs = [
                lang for lang in ocr_langs
                if lang in self._installed_languages
            ] or ["eng"]

            if self._local_tessdata:
                area = page.rect.width*page.rect.height
                safe_dpi = min(dpi,250,int(72*(12_000_000/max(1,area))**0.5))
                if safe_dpi<72 or max(page.rect.width,page.rect.height)*safe_dpi/72>12000:
                    raise ValueError("Page exceeds the OCR image limit")
                layer = page.get_textpage_ocr(language="+".join(available_langs),full=True,
                                              dpi=safe_dpi,tessdata=self._local_tessdata)
                text = page.get_text(textpage=layer).strip()
                retried = False
                # Mixed recognition misreads Tamil glyphs even on clean scans.
                # Retry only script-pure pages, keeping numbers and punctuation intact.
                if ("tam" in available_langs and len(re.findall(r"[\u0b80-\u0bff]", text)) >= 12
                        and not re.search(r"[a-zA-Z\u0900-\u097f]", text)):
                    try:
                        native = page.get_textpage_ocr(language="tam", full=True,
                            dpi=min(200,safe_dpi), tessdata=self._local_tessdata)
                        candidate = page.get_text(textpage=native).strip()
                        retried = True
                        def anchors(s):
                            return re.sub(r"[\u0b80-\u0be5\s]", "", s)
                        if anchors(candidate) == anchors(text) and .92 <= len(candidate)/len(text) <= 1.08:
                            layer, text, available_langs = native, candidate, ["tam"]
                    except (RuntimeError, ValueError):
                        pass
                if any("\u0900" <= c <= "\u097f" or "\u0b80" <= c <= "\u0bff" for c in text):
                    # Some embedded OCR layers omit spaces but retain glyph positions.
                    lines = []
                    for block in layer.extractRAWDICT()["blocks"]:
                        for line in block.get("lines", []):
                            chars = []
                            last = None
                            for span in line["spans"]:
                                for glyph in span["chars"]:
                                    box = glyph["bbox"]
                                    if last:
                                        gap = box[0] - last[2]
                                        width = min(box[2]-box[0], last[2]-last[0])
                                        if gap > max(.6, .22*width) and not (chars[-1].isspace() or glyph["c"].isspace()):
                                            chars.append(" ")
                                    chars.append(glyph["c"])
                                    last = box
                            lines.append("".join(chars))
                    text = "\n".join(lines).strip() or text
                if len(text)>len(fallback_text.strip()):
                    lang,confidence = detect_language_with_confidence(text)
                    return PageExtractionResult(page_number=page_num,text=text,method=ExtractionMethod.OCR,
                        language=lang,confidence=confidence,ocr_languages=available_langs,
                        ocr_text=text,digital_text=fallback_text.strip(),ocr_confidence=None,ocr_retried=retried)
                raise ValueError("OCR did not improve the readable text")
            ocr_text, avg_conf = self._run_tesseract_pass(page, available_langs, dpi=dpi, psm=6)
            retried = False

            first_report = extraction_quality_validator.assess_page(
                page_number=page_num,
                text=ocr_text,
                method="ocr",
                confidence=avg_conf,
                ocr_confidence=avg_conf,
            )

            # Retry once with higher DPI and layout segmentation if quality/confidence is poor
            if extraction_quality_validator.should_retry_ocr(first_report, avg_conf, already_retried=False):
                retried = True
                retry_dpi = max(dpi, 350)
                retry_text, retry_conf = self._run_tesseract_pass(page, available_langs, dpi=retry_dpi, psm=4)
                if retry_conf > avg_conf or (len(retry_text) > len(ocr_text) and retry_conf >= avg_conf - 0.05):
                    ocr_text = retry_text
                    avg_conf = retry_conf

            if len(ocr_text) > len(fallback_text.strip()):
                lang, lang_conf = detect_language_with_confidence(ocr_text)
                return PageExtractionResult(
                    page_number=page_num,
                    text=ocr_text,
                    method=ExtractionMethod.OCR,
                    language=lang,
                    confidence=min(lang_conf, avg_conf) if lang_conf > 0 else avg_conf,
                    ocr_languages=available_langs,
                    digital_text=fallback_text.strip(),
                    ocr_text=ocr_text,
                    ocr_confidence=avg_conf,
                    ocr_retried=retried,
                )
            else:
                lang, lang_conf = detect_language_with_confidence(fallback_text)
                return PageExtractionResult(
                    page_number=page_num,
                    text=fallback_text.strip(),
                    method=ExtractionMethod.DIGITAL if fallback_text.strip() else ExtractionMethod.NONE,
                    language=lang,
                    confidence=lang_conf,
                    digital_text=fallback_text.strip(),
                    ocr_text=ocr_text,
                    ocr_confidence=avg_conf,
                    ocr_retried=retried,
                )

        except Exception as e:
            logger.error(f"OCR failed for page {page_num}: {e}")
            lang, conf = detect_language_with_confidence(fallback_text)
            return PageExtractionResult(
                page_number=page_num,
                text=fallback_text.strip(),
                method=ExtractionMethod.DIGITAL if fallback_text.strip() else ExtractionMethod.NONE,
                language=lang,
                confidence=conf,
                digital_text=fallback_text.strip(),
                error=f"OCR failed: {str(e)}",
            )

    def is_scanned_pdf(self, file_path: str, sample_pages: int = 5) -> bool:
        """
        Quick check if a PDF is likely scanned (image-based).
        """
        try:
            doc = fitz.open(file_path)
            pages_to_check = min(len(doc), sample_pages)
            if pages_to_check == 0:
                doc.close()
                return False

            digital_ratio = 0.0
            for i in range(pages_to_check):
                text = doc[i].get_text()
                if len(text.strip()) >= self.MIN_DIGITAL_CHARS:
                    digital_ratio += 1.0

            doc.close()
            return (digital_ratio / pages_to_check) < 0.3

        except Exception:
            return False

    def get_page_count(self, file_path: str) -> int:
        """Get the number of pages in a PDF."""
        try:
            doc = fitz.open(file_path)
            count = len(doc)
            doc.close()
            return count
        except Exception:
            return 0


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

multilingual_pdf_processor = MultilingualPDFProcessor()
