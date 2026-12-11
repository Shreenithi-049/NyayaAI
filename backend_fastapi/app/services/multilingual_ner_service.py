"""
Multilingual Legal Named Entity Recognition (NER) Service

Supports English, Tamil, and Hindi Indian legal documents using a modular
rule-based Indian legal extraction engine (no external network download or GPU
required; original Unicode entity text is always preserved untranslated).

Supported entity types (14):
1.  COURT
2.  JUDGE
3.  PETITIONER
4.  RESPONDENT
5.  CASE_NUMBER
6.  JUDGMENT_DATE
7.  FILING_DATE
8.  ACT
9.  SECTION
10. ARTICLE
11. CITATION
12. REFERENCED_CASE
13. LEGAL_INSTITUTION
14. GOVERNMENT_AUTHORITY
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

from loguru import logger
from sqlalchemy.orm import Session

from app.models.legal_entity import LegalEntity
from app.services.multilingual_pdf_processor import (
    LanguageCode,
    detect_language_from_unicode,
)


ENTITY_TYPES = (
    "COURT",
    "JUDGE",
    "PETITIONER",
    "RESPONDENT",
    "CASE_NUMBER",
    "JUDGMENT_DATE",
    "FILING_DATE",
    "ACT",
    "SECTION",
    "ARTICLE",
    "CITATION",
    "REFERENCED_CASE",
    "LEGAL_INSTITUTION",
    "GOVERNMENT_AUTHORITY",
)

_PAGE_MARKER_RE = re.compile(r"---\s*Page\s+(\d+)\s*---")


@dataclass
class ExtractedEntity:
    entity_text: str
    entity_type: str
    source_language: str
    page_number: Optional[int] = None
    start_offset: Optional[int] = None
    end_offset: Optional[int] = None
    extraction_method: str = "rule-based"
    confidence_score: Optional[float] = None
    is_uncertain: bool = False
    verification_status: str = "unverified"

    def to_dict(self) -> dict:
        return {
            "entity_text": self.entity_text,
            "entity_type": self.entity_type,
            "source_language": self.source_language,
            "page_number": self.page_number,
            "start_offset": self.start_offset,
            "end_offset": self.end_offset,
            "extraction_method": self.extraction_method,
            "confidence_score": self.confidence_score,
            "is_uncertain": self.is_uncertain,
            "verification_status": self.verification_status,
        }


@dataclass
class PatternSpec:
    entity_type: str
    regex: re.Pattern
    confidence: float
    is_uncertain: bool = False
    group: int = 0
    header_only: bool = False


def _compile_patterns() -> list[PatternSpec]:
    I = re.IGNORECASE
    U = re.UNICODE
    return [
        # 1. COURT
        PatternSpec(
            "COURT",
            re.compile(
                r"\b(?:Supreme\s+Court\s+of\s+India|"
                r"High\s+Court\s+of\s+[A-Z][A-Za-z\s&]{2,45}|"
                r"(?:Delhi|Bombay|Madras|Calcutta|Karnataka|Allahabad|Kerala|Gujarat|Patna|Punjab\s+and\s+Haryana|Rajasthan|Telangana|Andhra\s+Pradesh)\s+High\s+Court|"
                r"(?:District|Sessions|Family|Commercial|Labour|Magistrate)\s+Court|"
                r"National\s+Company\s+Law\s+(?:Appellate\s+)?Tribunal|"
                r"Income\s+Tax\s+Appellate\s+Tribunal)\b",
                I,
            ),
            confidence=0.84,
        ),
        PatternSpec(
            "COURT",
            re.compile(
                r"(?:இந்திய\s+உச்ச\s+நீதிமன்றம்|உச்ச\s+நீதிமன்றம்|"
                r"(?:சென்னை|மதுரை)\s+உயர்\s*நீதிமன்றம்|உயர்\s*நீதிமன்றம்|"
                r"மாவட்ட\s+நீதிமன்றம்|குடும்ப\s+நல\s+நீதிமன்றம்|அமர்வு\s+நீதிமன்றம்)",
                U,
            ),
            confidence=0.84,
        ),
        PatternSpec(
            "COURT",
            re.compile(
                r"(?:भारत\s+का\s+सर्वोच्च\s+न्यायालय|सर्वोच्च\s+न्यायालय|उच्चतम\s+न्यायालय|"
                r"(?:इलाहाबाद|दिल्ली|पटना|बॉम्बे|मद्रास|कलकत्ता)\s+उच्च\s+न्यायालय|"
                r"उच्च\s+न्यायालय|जिला\s+न्यायालय|सत्र\s+न्यायालय|पारिवारिक\s+न्यायालय)",
                U,
            ),
            confidence=0.84,
        ),

        # 2. JUDGE
        PatternSpec(
            "JUDGE",
            re.compile(
                r"Hon'?ble\s+(?:Mr\.?|Ms\.?|Mrs\.?|Dr\.?)?\s*(?:Chief\s+)?Justice\s+[A-Z][A-Za-z.\s]{2,45}?(?=\s*(?:,|\n|and\b|&|;|\)|$))",
                I,
            ),
            confidence=0.80,
        ),
        PatternSpec(
            "JUDGE",
            re.compile(r"(?:CORAM|BENCH|Author)\s*:\s*([^\n]{3,140})", I),
            confidence=0.76,
            group=1,
            header_only=True,
        ),
        PatternSpec(
            "JUDGE",
            re.compile(r"(?:மாண்புமிகு\s+)?நீதிபதி\s+([^\n,;।]{2,60})", U),
            confidence=0.80,
        ),
        PatternSpec(
            "JUDGE",
            re.compile(r"(?:माननीय\s+)?न्यायमूर्ति\s+([^\n,;।]{2,60})", U),
            confidence=0.80,
        ),

        # 3. PETITIONER (explicit label -> higher confidence)
        PatternSpec(
            "PETITIONER",
            re.compile(
                r"(?m)^[ \t]*(?:Petitioner|Appellant|Plaintiff|Complainant)\s*(?:\([^)]+\))?\s*[:\-]+\s*([^\n]{2,100})",
                I,
            ),
            confidence=0.78,
            group=1,
            header_only=True,
        ),
        PatternSpec(
            "PETITIONER",
            re.compile(r"(?m)^[ \t]*(?:மனுதாரர்|மேல்முறையீட்டாளர்|வாதி)\s*[:\-]+\s*([^\n]{2,100})", U),
            confidence=0.78,
            group=1,
            header_only=True,
        ),
        PatternSpec(
            "PETITIONER",
            re.compile(r"(?m)^[ \t]*(?:याचिकाकर्ता|अपीलकर्ता|वादी)\s*[:\-]+\s*([^\n]{2,100})", U),
            confidence=0.78,
            group=1,
            header_only=True,
        ),

        # 4. RESPONDENT (explicit label -> higher confidence)
        PatternSpec(
            "RESPONDENT",
            re.compile(
                r"(?m)^[ \t]*(?:Respondent|Defendant|Opposite\s+Party)\s*(?:\([^)]+\))?\s*[:\-]+\s*([^\n]{2,100})",
                I,
            ),
            confidence=0.78,
            group=1,
            header_only=True,
        ),
        PatternSpec(
            "RESPONDENT",
            re.compile(r"(?m)^[ \t]*(?:எதிர்மனுதாரர்|பிரதிவாதி)\s*[:\-]+\s*([^\n]{2,100})", U),
            confidence=0.78,
            group=1,
            header_only=True,
        ),
        PatternSpec(
            "RESPONDENT",
            re.compile(r"(?m)^[ \t]*(?:प्रतिवादी|प्रत्यर्थी)\s*[:\-]+\s*([^\n]{2,100})", U),
            confidence=0.78,
            group=1,
            header_only=True,
        ),

        # 5. CASE_NUMBER
        PatternSpec(
            "CASE_NUMBER",
            re.compile(
                r"\b(?:Writ\s+Petition|Criminal\s+Appeal|Civil\s+Appeal|Special\s+Leave\s+Petition|"
                r"SLP|Crl\.?\s*A\.?|W\.?P\.?|C\.?A\.?|O\.?S\.?|M\.?A\.?)"
                r"(?:\s*\([^)]+\))?\s*(?:No\.?)?\s*[-:]?\s*[A-Z0-9-]{1,20}(?:/\d{4}|\s+of\s+\d{4})\b",
                I,
            ),
            confidence=0.82,
        ),
        PatternSpec(
            "CASE_NUMBER",
            re.compile(r"(?:Case\s*(?:No\.?)?\s*:?\s*-+\s*)([A-Z0-9\s./-]{3,50}\d{4})", I),
            confidence=0.72,
            group=1,
            header_only=True,
        ),
        PatternSpec(
            "CASE_NUMBER",
            re.compile(r"(?:ரிட்\s+மனு|வழக்கு|குற்றவியல்\s+மேல்முறையீடு)\s+எண்\.?\s*[:\-]?\s*[\d/.-]+", U),
            confidence=0.82,
        ),
        PatternSpec(
            "CASE_NUMBER",
            re.compile(r"(?:रिट\s+याचिका|वाद|आपराधिक\s+अपील|प्रकरण)\s+(?:संख्या|क्रमांक)\s*[:\-]?\s*[\d/.-]+", U),
            confidence=0.82,
        ),

        # 6. JUDGMENT_DATE
        PatternSpec(
            "JUDGMENT_DATE",
            re.compile(
                r"(?:Judgment\s+Date|Date\s+of\s+(?:Judgment|Decision|Order)|Decided\s+on|Pronounced\s+on)\s*[:\-]?\s*"
                r"(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+\s*,?\s*\d{4})",
                I,
            ),
            confidence=0.80,
            group=1,
        ),
        PatternSpec(
            "JUDGMENT_DATE",
            re.compile(r"(?:தீர்ப்பு\s+(?:நாள்|தேதி)|உத்தரவு\s+தேதி)\s*[:\-]?\s*([^\n,;]{4,35})", U),
            confidence=0.78,
            group=1,
        ),
        PatternSpec(
            "JUDGMENT_DATE",
            re.compile(r"(?:निर्णय\s+(?:दिनांक|तिथि)|आदेश\s+दिनांक)\s*[:\-]?\s*([^\n,;।]{4,35})", U),
            confidence=0.78,
            group=1,
        ),

        # 7. FILING_DATE
        PatternSpec(
            "FILING_DATE",
            re.compile(
                r"(?:Date\s+of\s+Filing|Filing\s+Date|Filed\s+on|Instituted\s+on)\s*[:\-]?\s*"
                r"(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+\s*,?\s*\d{4})",
                I,
            ),
            confidence=0.80,
            group=1,
        ),
        PatternSpec(
            "FILING_DATE",
            re.compile(r"(?:தாக்கல்\s+(?:செய்த\s+)?தேதி)\s*[:\-]?\s*([^\n,;]{4,35})", U),
            confidence=0.78,
            group=1,
        ),
        PatternSpec(
            "FILING_DATE",
            re.compile(r"(?:दायर\s+(?:करने\s+की\s+)?(?:दिनांक|तिथि)|प्रस्तुति\s+दिनांक)\s*[:\-]?\s*([^\n,;।]{4,35})", U),
            confidence=0.78,
            group=1,
        ),

        # 8. ACT
        PatternSpec(
            "ACT",
            re.compile(
                r"\b(?:Constitution\s+of\s+India|Indian\s+Penal\s+Code(?:\s*,?\s*1860)?|"
                r"Code\s+of\s+Criminal\s+Procedure(?:\s*,?\s*1973)?|"
                r"Code\s+of\s+Civil\s+Procedure(?:\s*,?\s*1908)?|"
                r"Indian\s+Evidence\s+Act(?:\s*,?\s*1872)?|"
                r"Bharatiya\s+Nyaya\s+Sanhita(?:\s*,?\s*2023)?|"
                r"[A-Z][A-Za-z&,\s]{2,55}\s+Act(?:,?\s*\d{4})?)\b"
            ),
            confidence=0.78,
        ),
        PatternSpec(
            "ACT",
            re.compile(
                r"(?:இந்திய\s+அரசியலமைப்பு(?:\s+சட்டம்)?|இந்திய\s+தண்டனைச்?\s+சட்டம்|"
                r"குற்றவியல்\s+நடைமுறைச்?\s+சட்டம்|[\u0B80-\u0BFF\s]{4,60}\s+சட்டம்(?:,?\s*\d{4})?)",
                U,
            ),
            confidence=0.76,
        ),
        PatternSpec(
            "ACT",
            re.compile(
                r"(?:भारतीय\s+संविधान|भारतीय\s+दंड\s+संहिता|दंड\s+प्रक्रिया\s+संहिता|"
                r"[\u0900-\u097F\s]{4,60}\s+(?:अधिनियम|संहिता)(?:,?\s*\d{4})?)",
                U,
            ),
            confidence=0.76,
        ),

        # 9. SECTION (including subsections)
        PatternSpec(
            "SECTION",
            re.compile(
                r"\b(?:Sections?|Secs?\.?|S\.)\s+\d+[A-Za-z]*(?:\(\d+\))*(?:\([a-z]+\))*"
                r"(?:\s*(?:,|and|&)\s*\d+[A-Za-z]*(?:\(\d+\))*)?",
                I,
            ),
            confidence=0.83,
        ),
        PatternSpec(
            "SECTION",
            re.compile(r"பிரிவு\s+\d+[A-Za-z]*(?:\(\d+\))*", U),
            confidence=0.83,
        ),
        PatternSpec(
            "SECTION",
            re.compile(r"धारा\s+\d+[A-Za-z]*(?:\(\d+\))*", U),
            confidence=0.83,
        ),

        # 10. ARTICLE
        PatternSpec(
            "ARTICLE",
            re.compile(r"\bArticles?\s+\d+[A-Za-z]*(?:\(\d+\))*(?:\s*(?:,|and|&)\s*\d+[A-Za-z]*)?", I),
            confidence=0.83,
        ),
        PatternSpec(
            "ARTICLE",
            re.compile(r"(?:அரசியலமைப்பு\s+)?சரத்து\s+\d+[A-Za-z]*(?:\(\d+\))*", U),
            confidence=0.82,
        ),
        PatternSpec(
            "ARTICLE",
            re.compile(r"अनुच्छेद\s+\d+[A-Za-z]*(?:\(\d+\))*", U),
            confidence=0.83,
        ),

        # 11. CITATION
        PatternSpec(
            "CITATION",
            re.compile(
                r"(?:\((?:19|20)\d{2}\)\s*\d+\s*(?:SCC|SCR|MLJ|CriLJ|DLT|SCALE)\s*\d+|"
                r"\b(?:19|20)\d{2}\s*\(?\d+\)?\s*(?:SCC|SCR|MLJ|CriLJ|DLT|SCALE)\s*\d+|"
                r"\bAIR\s+(?:19|20)\d{2}\s+[A-Z]{2,15}\s*\d+)\b"
            ),
            confidence=0.85,
        ),

        # 12. REFERENCED_CASE
        PatternSpec(
            "REFERENCED_CASE",
            re.compile(
                r"\b([A-Z][A-Za-z.&'\s]{1,50}\s+(?:v\.?|vs\.?|versus)\s+[A-Z][A-Za-z.&'\s]{1,50})(?=\s*(?:,|\(|\n|;|\.|\[|$))"
            ),
            confidence=0.68,
            is_uncertain=False,
            group=1,
        ),
        PatternSpec(
            "REFERENCED_CASE",
            re.compile(r"([\u0B80-\u0BFF\s]{2,45}\s+எதிர்\s+[\u0B80-\u0BFF\s]{2,45})", U),
            confidence=0.68,
            group=1,
        ),
        PatternSpec(
            "REFERENCED_CASE",
            re.compile(r"([\u0900-\u097F\s]{2,45}\s+बनाम\s+[\u0900-\u097F\s]{2,45})", U),
            confidence=0.68,
            group=1,
        ),

        # 13. LEGAL_INSTITUTION
        PatternSpec(
            "LEGAL_INSTITUTION",
            re.compile(
                r"\b(?:Bar\s+Council\s+of\s+India|State\s+Bar\s+Council|Law\s+Commission\s+of\s+India|"
                r"(?:National|State|District)\s+Legal\s+Services\s+Authority|NALSA|Lok\s+Adalat)\b",
                I,
            ),
            confidence=0.82,
        ),
        PatternSpec(
            "LEGAL_INSTITUTION",
            re.compile(r"(?:இந்திய\s+வழக்கறிஞர்\s+மன்றம்|சட்டப்\s+பணிகள்\s+ஆணையம்|மக்கள்\s+நீதிமன்றம்)", U),
            confidence=0.80,
        ),
        PatternSpec(
            "LEGAL_INSTITUTION",
            re.compile(r"(?:बार\s+काउंसिल\s+ऑफ\s+इंडिया|विधि\s+आयोग|विधिक\s+सेवा\s+प्राधिकरण|लोक\s+अदालत)", U),
            confidence=0.80,
        ),

        # 14. GOVERNMENT_AUTHORITY
        PatternSpec(
            "GOVERNMENT_AUTHORITY",
            re.compile(
                r"\b(?:Union\s+of\s+India|Government\s+of\s+India|State\s+of\s+[A-Z][A-Za-z\s]{2,30}|"
                r"Ministry\s+of\s+[A-Z][A-Za-z\s&]{2,45}|Central\s+Bureau\s+of\s+Investigation|"
                r"Enforcement\s+Directorate|Securities\s+and\s+Exchange\s+Board\s+of\s+India|"
                r"Reserve\s+Bank\s+of\s+India|Income\s+Tax\s+Department|District\s+Collector|"
                r"Director\s+General\s+of\s+Police)\b"
            ),
            confidence=0.80,
        ),
        PatternSpec(
            "GOVERNMENT_AUTHORITY",
            re.compile(r"(?:இந்திய\s+ஒன்றியம்|தமிழ்நாடு\s+அரசு|மத்திய\s+அரசு|மாவட்ட\s+ஆட்சியர்|காவல்துறை)", U),
            confidence=0.78,
        ),
        PatternSpec(
            "GOVERNMENT_AUTHORITY",
            re.compile(r"(?:भारत\s+संघ|भारत\s+सरकार|(?:उत्तर\s+प्रदेश|बिहार|मध्य\s+प्रदेश)\s+राज्य|जिला\s+मजिस्ट्रेट|प्रवर्तन\s+निदेशालय|आयकर\s+विभाग)", U),
            confidence=0.78,
        ),
    ]


_COMPILED_PATTERNS = _compile_patterns()
_CASE_CAPTION_SPLIT_RE = re.compile(r"\s+(?:v\.?|vs\.?|versus|எதிர்|बनाम)\s+", re.IGNORECASE)


class MultilingualNERService:
    """
    Modular rule-based legal NER service preserving original Unicode entities,
    character offsets, page numbers, and calibrated confidence/uncertainty.
    """

    def extract_entities(
        self,
        text: str,
        default_language: str = "en",
    ) -> list[ExtractedEntity]:
        """Extract legal entities from *text*. Never raises; returns [] on empty input."""
        if not text or not text.strip():
            return []

        page_offsets, page_nums = _build_page_index(text)
        entities: list[ExtractedEntity] = []
        seen_keys: set[tuple[str, str, Optional[int]]] = set()

        has_explicit_petitioner = False
        has_explicit_respondent = False

        for spec in _COMPILED_PATTERNS:
            search_text = text[:4000] if spec.header_only else text
            try:
                for match in spec.regex.finditer(search_text):
                    raw_val = match.group(spec.group)
                    cleaned = _clean_entity_value(raw_val)
                    if not cleaned or len(cleaned) < 2:
                        continue

                    start = match.start(spec.group)
                    end = match.end(spec.group)
                    page_num = _resolve_page_number(start, page_offsets, page_nums)
                    lang = _entity_language(cleaned, default_language)

                    dedup_key = (spec.entity_type, cleaned, page_num)
                    if dedup_key in seen_keys:
                        continue
                    seen_keys.add(dedup_key)

                    if spec.entity_type == "PETITIONER":
                        has_explicit_petitioner = True
                    elif spec.entity_type == "RESPONDENT":
                        has_explicit_respondent = True

                    entities.append(
                        ExtractedEntity(
                            entity_text=cleaned,
                            entity_type=spec.entity_type,
                            source_language=lang,
                            page_number=page_num,
                            start_offset=start,
                            end_offset=end,
                            extraction_method="rule-based",
                            confidence_score=spec.confidence,
                            is_uncertain=spec.is_uncertain,
                            verification_status="uncertain" if spec.is_uncertain else "unverified",
                        )
                    )
            except Exception as exc:
                logger.warning("NER pattern failed for type={}: {}", spec.entity_type, exc)

        # Fallback: infer uncertain PETITIONER / RESPONDENT from first REFERENCED_CASE in header
        if not has_explicit_petitioner or not has_explicit_respondent:
            for ent in list(entities):
                if ent.entity_type == "REFERENCED_CASE" and (ent.start_offset or 0) < 2500:
                    parts = _CASE_CAPTION_SPLIT_RE.split(ent.entity_text, maxsplit=1)
                    if len(parts) == 2:
                        p_name, r_name = parts[0].strip(), parts[1].strip()
                        if p_name and not has_explicit_petitioner and ("PETITIONER", p_name, ent.page_number) not in seen_keys:
                            seen_keys.add(("PETITIONER", p_name, ent.page_number))
                            entities.append(
                                ExtractedEntity(
                                    entity_text=p_name,
                                    entity_type="PETITIONER",
                                    source_language=_entity_language(p_name, default_language),
                                    page_number=ent.page_number,
                                    start_offset=ent.start_offset,
                                    end_offset=(ent.start_offset or 0) + len(p_name),
                                    extraction_method="rule-based",
                                    confidence_score=0.55,
                                    is_uncertain=True,
                                    verification_status="uncertain",
                                )
                            )
                            has_explicit_petitioner = True
                        if r_name and not has_explicit_respondent and ("RESPONDENT", r_name, ent.page_number) not in seen_keys:
                            seen_keys.add(("RESPONDENT", r_name, ent.page_number))
                            entities.append(
                                ExtractedEntity(
                                    entity_text=r_name,
                                    entity_type="RESPONDENT",
                                    source_language=_entity_language(r_name, default_language),
                                    page_number=ent.page_number,
                                    start_offset=(ent.end_offset or len(r_name)) - len(r_name),
                                    end_offset=ent.end_offset,
                                    extraction_method="rule-based",
                                    confidence_score=0.55,
                                    is_uncertain=True,
                                    verification_status="uncertain",
                                )
                            )
                            has_explicit_respondent = True
                        break

        return entities

    def persist_entities(
        self,
        db: Session,
        document_id: int,
        entities: Iterable[ExtractedEntity],
        replace_existing: bool = True,
    ) -> int:
        """
        Persist extracted entities for *document_id* without creating duplicates.
        Replaces prior extracted rows cleanly in the caller's transaction.
        """
        if replace_existing:
            db.query(LegalEntity).filter(
                LegalEntity.document_id == document_id
            ).delete(synchronize_session=False)

        now = datetime.now(timezone.utc)
        count = 0
        for ent in entities:
            row = LegalEntity(
                document_id=document_id,
                entity_text=ent.entity_text,
                entity_type=ent.entity_type,
                source_language=ent.source_language,
                page_number=ent.page_number,
                start_offset=ent.start_offset,
                end_offset=ent.end_offset,
                extraction_method=ent.extraction_method,
                confidence_score=ent.confidence_score,
                verification_status=ent.verification_status,
                is_uncertain=ent.is_uncertain,
                created_at=now,
                updated_at=now,
            )
            db.add(row)
            count += 1
        return count


def _build_page_index(text: str) -> tuple[list[int], list[int]]:
    offsets: list[int] = []
    pages: list[int] = []
    for m in _PAGE_MARKER_RE.finditer(text):
        offsets.append(m.start())
        pages.append(int(m.group(1)))
    return offsets, pages


def _resolve_page_number(
    offset: int,
    page_offsets: list[int],
    page_nums: list[int],
) -> Optional[int]:
    if not page_offsets:
        return 1
    idx = bisect.bisect_right(page_offsets, offset) - 1
    return page_nums[idx] if idx >= 0 else page_nums[0]


def _clean_entity_value(value: str) -> str:
    cleaned = re.sub(r"\s+", " ", (value or "")).strip(" \t\r\n.,;:-")
    return cleaned


def _entity_language(entity_text: str, default_language: str) -> str:
    detected = detect_language_from_unicode(entity_text)
    if detected in (LanguageCode.TAMIL, LanguageCode.HINDI, LanguageCode.MIXED):
        return detected.value
    if default_language in ("en", "ta", "hi", "mixed"):
        return "en" if detected == LanguageCode.ENGLISH and default_language == "en" else (
            default_language if detected == LanguageCode.UNKNOWN else detected.value
        )
    return detected.value


multilingual_ner_service = MultilingualNERService()
