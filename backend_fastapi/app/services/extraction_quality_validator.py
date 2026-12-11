"""
Extraction Quality Validator (Task 4.2)

Evaluates page-level and document-level extraction quality across digital and OCR
outputs while respecting legitimate short pages (signatures, short orders, tables).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Optional


class QualityLevel(str, Enum):
    GOOD = "good"
    ACCEPTABLE = "acceptable"
    POOR = "poor"
    FAILED = "failed"


@dataclass
class PageQualityReport:
    page_number: int
    quality: QualityLevel
    is_empty: bool
    is_legitimate_short_page: bool
    is_garbled: bool
    low_ocr_confidence: bool
    readable_ratio: float
    issues: list[str] = field(default_factory=list)


@dataclass
class DocumentQualityReport:
    overall_quality: QualityLevel
    total_pages: int
    good_pages: int
    acceptable_pages: int
    poor_pages: int
    failed_pages: int
    empty_pages: int
    average_ocr_confidence: Optional[float]
    issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "overall_quality": self.overall_quality.value,
            "total_pages": self.total_pages,
            "good_pages": self.good_pages,
            "acceptable_pages": self.acceptable_pages,
            "poor_pages": self.poor_pages,
            "failed_pages": self.failed_pages,
            "empty_pages": self.empty_pages,
            "average_ocr_confidence": (
                round(self.average_ocr_confidence, 3)
                if self.average_ocr_confidence is not None
                else None
            ),
            "issues": self.issues,
        }


_SHORT_PAGE_MARKERS = re.compile(
    r"(?i)(sd/-|signed|signature|judge|justice|order|dated|petition|page\s+\d+|"
    r"table|annexure|exhibit|verify|verified|நீதிபதி|உத்தரவு|கையொப்பம்|"
    r"न्यायाधीश|आदेश|हस्ताक्षर|दिनांक)"
)
_TAMIL_OR_DEVA = re.compile(r"[\u0900-\u097F\u0B80-\u0BFF]")
_REPLACEMENT_CHARS = re.compile(r"[\ufffd\x00-\x08\x0b\x0c\x0e-\x1f]")
_REPEATED_JUNK = re.compile(r"(.)\1{9,}")


def _is_readable_char(ch: str) -> bool:
    code = ord(ch)
    return (
        ch.isalnum()
        or 0x0900 <= code <= 0x097F
        or 0x0B80 <= code <= 0x0BFF
        or ch in ".,;:'\"()-/\\[]{}%$@#&*+=<>?!"
    )


class ExtractionQualityValidator:
    """Assess extraction and OCR quality without falsely failing short legal pages."""

    LOW_OCR_CONFIDENCE_THRESHOLD = 0.55
    MIN_READABLE_RATIO = 0.60
    MIN_GOOD_WORDS = 20

    def assess_page(
        self,
        page_number: int,
        text: str,
        method: str,
        confidence: float = 1.0,
        ocr_confidence: Optional[float] = None,
        error: Optional[str] = None,
    ) -> PageQualityReport:
        stripped = (text or "").strip()
        issues: list[str] = []

        if error:
            issues.append(error)

        if not stripped:
            issues.append("empty_page")
            return PageQualityReport(
                page_number=page_number,
                quality=QualityLevel.FAILED,
                is_empty=True,
                is_legitimate_short_page=False,
                is_garbled=False,
                low_ocr_confidence=False,
                readable_ratio=0.0,
                issues=issues,
            )

        non_ws = [c for c in stripped if not c.isspace()]
        total_nws = len(non_ws) or 1
        readable_count = sum(1 for c in non_ws if _is_readable_char(c))
        readable_ratio = readable_count / total_nws

        bad_chars = len(_REPLACEMENT_CHARS.findall(stripped))
        has_repeated_junk = bool(_REPEATED_JUNK.search(stripped))
        words = stripped.split()
        word_count = len(words)
        avg_word_len = sum(len(w) for w in words) / max(1, word_count)

        # Garbled detection: corrupted encodings, heavy symbol noise, or giant unbroken tokens
        is_garbled = (
            bad_chars > max(2, int(total_nws * 0.05))
            or readable_ratio < self.MIN_READABLE_RATIO
            or has_repeated_junk
            or (word_count >= 5 and avg_word_len > 35 and not _TAMIL_OR_DEVA.search(stripped))
        )
        if is_garbled:
            issues.append("garbled_or_noisy_text")

        eff_ocr_conf = ocr_confidence if ocr_confidence is not None else (
            confidence if method == "ocr" else None
        )
        low_ocr = eff_ocr_conf is not None and eff_ocr_conf < self.LOW_OCR_CONFIDENCE_THRESHOLD
        if low_ocr:
            issues.append(f"low_ocr_confidence:{eff_ocr_conf:.2f}")

        # Legitimate short page (signatures, short order, tabular/numeric rows)
        has_meaningful_tokens = any(len(w) >= 2 for w in words) and readable_ratio >= 0.75
        is_short = word_count < self.MIN_GOOD_WORDS
        is_legit_short = is_short and (
            has_meaningful_tokens or bool(_SHORT_PAGE_MARKERS.search(stripped))
        )
        if is_short and not is_garbled:
            issues.append("low_text_density")

        # Determine quality tier
        if is_garbled and (eff_ocr_conf is not None and eff_ocr_conf < 0.30 or readable_ratio < 0.35):
            quality = QualityLevel.FAILED
        elif is_garbled or (low_ocr and (eff_ocr_conf or 0.0) < 0.45):
            quality = QualityLevel.POOR
        elif low_ocr or is_legit_short or (is_short and has_meaningful_tokens):
            quality = QualityLevel.ACCEPTABLE
        elif word_count >= self.MIN_GOOD_WORDS and readable_ratio >= 0.75:
            quality = QualityLevel.GOOD
        else:
            quality = QualityLevel.POOR

        return PageQualityReport(
            page_number=page_number,
            quality=quality,
            is_empty=False,
            is_legitimate_short_page=is_legit_short,
            is_garbled=is_garbled,
            low_ocr_confidence=low_ocr,
            readable_ratio=readable_ratio,
            issues=issues,
        )

    def should_retry_ocr(
        self,
        report: PageQualityReport,
        ocr_confidence: Optional[float],
        already_retried: bool,
    ) -> bool:
        """Retry OCR at most once when confidence is low or output looks garbled."""
        if already_retried:
            return False
        if report.quality in (QualityLevel.POOR, QualityLevel.FAILED):
            return True
        if ocr_confidence is not None and ocr_confidence < self.LOW_OCR_CONFIDENCE_THRESHOLD:
            return True
        return False

    def assess_document(self, page_reports: Iterable[PageQualityReport]) -> DocumentQualityReport:
        reports = list(page_reports)
        total = len(reports)
        if total == 0:
            return DocumentQualityReport(
                overall_quality=QualityLevel.FAILED,
                total_pages=0,
                good_pages=0,
                acceptable_pages=0,
                poor_pages=0,
                failed_pages=0,
                empty_pages=0,
                average_ocr_confidence=None,
                issues=["no_pages"],
            )

        good = sum(1 for r in reports if r.quality == QualityLevel.GOOD)
        acc = sum(1 for r in reports if r.quality == QualityLevel.ACCEPTABLE)
        poor = sum(1 for r in reports if r.quality == QualityLevel.POOR)
        failed = sum(1 for r in reports if r.quality == QualityLevel.FAILED)
        empty = sum(1 for r in reports if r.is_empty)

        usable = good + acc
        doc_issues: list[str] = []
        if empty == total:
            doc_issues.append("all_pages_empty")
        elif empty > 0:
            doc_issues.append(f"empty_pages:{empty}")
        if poor > 0:
            doc_issues.append(f"poor_pages:{poor}")

        if usable == 0 and poor == 0:
            overall = QualityLevel.FAILED
        elif usable == 0:
            overall = QualityLevel.POOR
        elif good >= max(1, total // 2) and failed == 0 and poor == 0:
            overall = QualityLevel.GOOD
        elif usable >= 1 and (poor + failed) <= total // 2:
            overall = QualityLevel.ACCEPTABLE
        else:
            overall = QualityLevel.POOR

        return DocumentQualityReport(
            overall_quality=overall,
            total_pages=total,
            good_pages=good,
            acceptable_pages=acc,
            poor_pages=poor,
            failed_pages=failed,
            empty_pages=empty,
            average_ocr_confidence=None,
            issues=doc_issues,
        )


extraction_quality_validator = ExtractionQualityValidator()
