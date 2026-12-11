"""
Multilingual Legal Document Classification and Metadata Extraction Service

Supports English, Tamil, and Hindi legal documents across:
- judgment
- order
- petition
- appeal
- legal_notice
- contract
- act
- other
- unclassified (when evidence is insufficient)

Never assumes every document is a judgment and never treats user-selected
upload category as an authoritative classification.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Iterable, Optional

from app.services.multilingual_ner_service import ExtractedEntity


class LegalDocumentType(str, Enum):
    JUDGMENT = "judgment"
    ORDER = "order"
    PETITION = "petition"
    APPEAL = "appeal"
    LEGAL_NOTICE = "legal_notice"
    CONTRACT = "contract"
    ACT = "act"
    OTHER = "other"
    UNCLASSIFIED = "unclassified"


@dataclass
class ClassificationResult:
    document_type: LegalDocumentType
    confidence: float
    classification_method: str
    classification_status: str  # 'classified', 'uncertain', 'unclassified', 'failed'
    indicators: list[str] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "document_type": self.document_type.value,
            "confidence": round(self.confidence, 3),
            "classification_method": self.classification_method,
            "classification_status": self.classification_status,
            "indicators": self.indicators,
            "scores": {k: round(v, 3) for k, v in self.scores.items()},
        }


# Weighted indicator patterns per document type (EN + TA + HI)
_DOC_TYPE_RULES: dict[LegalDocumentType, list[tuple[str, re.Pattern, float]]] = {
    LegalDocumentType.LEGAL_NOTICE: [
        ("en_legal_notice_heading", re.compile(r"\b(?:LEGAL\s+NOTICE|DEMAND\s+NOTICE|STATUTORY\s+NOTICE|SHOW\s+CAUSE\s+NOTICE)\b", re.I), 3.0),
        ("en_notice_phrases", re.compile(r"\b(?:under\s+instructions\s+from\s+my\s+client|hereby\s+call\s+upon\s+you|within\s+\d+\s+days\s+of\s+receipt\s+of\s+this\s+notice|failing\s+which\s+legal\s+action)\b", re.I), 2.0),
        ("ta_notice", re.compile(r"(?:சட்ட\s+அறிவிப்பு|வக்கீல்\s+நோட்டீஸ்|அறிவிப்பு\s+கடிதம்|நாட்களுக்குள்\s+பதில்)", re.U), 3.0),
        ("hi_notice", re.compile(r"(?:विधिक\s+सूचना|कानूनी\s+नोटिस|लीगल\s+नोटिस|मांग\s+नोटिस|दिनों\s+के\s+भीतर\s+उत्तर)", re.U), 3.0),
    ],
    LegalDocumentType.CONTRACT: [
        ("en_contract_heading", re.compile(r"\b(?:AGREEMENT|CONTRACT|DEED\s+OF|MEMORANDUM\s+OF\s+UNDERSTANDING|NON-DISCLOSURE\s+AGREEMENT|LEASE\s+DEED|SALE\s+DEED)\b", re.I), 2.8),
        ("en_contract_clauses", re.compile(r"\b(?:WHEREAS|NOW\s+THIS\s+AGREEMENT\s+WITNESSETH|IN\s+WITNESS\s+WHEREOF|INDEMNITY|TERMINATION\s+CLAUSE|GOVERNING\s+LAW|PARTY\s+OF\s+THE\s+FIRST\s+PART|CONSIDERATION)\b", re.I), 1.8),
        ("ta_contract", re.compile(r"(?:ஒப்பந்தம்|உடன்படிக்கை|கிரய\s+பத்திரம்|குத்தகை\s+ஒப்பந்தம்|சாட்சிகள்\s+முன்னிலையில்)", re.U), 2.8),
        ("hi_contract", re.compile(r"(?:अनुबंध|करार|समझौता\s+पत्र|विक्रय\s+विलेख|पट्टा\s+विलेख|गवाहों\s+की\s+उपस्थिति)", re.U), 2.8),
    ],
    LegalDocumentType.PETITION: [
        ("en_petition_heading", re.compile(r"\b(?:WRIT\s+PETITION|PETITION\s+UNDER\s+ARTICLE|SPECIAL\s+LEAVE\s+PETITION|BAIL\s+APPLICATION|MISCELLANEOUS\s+APPLICATION)\b", re.I), 2.6),
        ("en_petition_prayer", re.compile(r"\b(?:MOST\s+RESPECTFULLY\s+SHEWETH|PRAYER\s*:|IT\s+IS\s+THEREFORE\s+PRAYED|HUMBLY\s+PRAYS)\b", re.I), 2.4),
        ("ta_petition", re.compile(r"(?:ரிட்\s+மனு|பிணை\s+மனு|மனுதாரர்\s+பணிவுடன்\s+கேட்டுக்கொள்வது|பிரார்த்தனை)", re.U), 2.6),
        ("hi_petition", re.compile(r"(?:रिट\s+याचिका|जमानत\s+याचिका|प्रार्थना\s+पत्र|याचिकाकर्ता\s+विनम्र\s+निवेदन|प्रार्थना\s*:)", re.U), 2.6),
    ],
    LegalDocumentType.APPEAL: [
        ("en_appeal_heading", re.compile(r"\b(?:CRIMINAL\s+APPEAL|CIVIL\s+APPEAL|MEMORANDUM\s+OF\s+APPEAL|FIRST\s+APPEAL|SECOND\s+APPEAL|APPEAL\s+AGAINST\s+(?:JUDGMENT|ORDER))\b", re.I), 2.7),
        ("en_appeal_grounds", re.compile(r"\b(?:GROUNDS\s+OF\s+APPEAL|IMPUGNED\s+(?:JUDGMENT|ORDER)|APPELLANT\s+CHALLENGES)\b", re.I), 2.0),
        ("ta_appeal", re.compile(r"(?:மேல்முறையீடு|குற்றவியல்\s+மேல்முறையீடு|உரிமையியல்\s+மேல்முறையீடு|மேல்முறையீட்டு\s+காரணங்கள்)", re.U), 2.7),
        ("hi_appeal", re.compile(r"(?:आपराधिक\s+अपील|दीवानी\s+अपील|अपील\s+ज्ञापन|आक्षेपित\s+आदेश|अपील\s+के\s+आधार)", re.U), 2.7),
    ],
    LegalDocumentType.ORDER: [
        ("en_order_heading", re.compile(r"\b(?:INTERIM\s+ORDER|FINAL\s+ORDER|COURT\s+ORDER|STAY\s+ORDER|BAIL\s+ORDER|OPERATIVE\s+ORDER|ORDER\s+SHEET)\b", re.I), 2.5),
        ("en_order_directives", re.compile(r"\b(?:IT\s+IS\s+ORDERED\s+THAT|THE\s+COURT\s+DIRECTS|LIST\s+ON|ISSUE\s+NOTICE|STAYED\s+TILL\s+NEXT\s+DATE|ORDER\s+ACCORDINGLY)\b", re.I), 1.9),
        ("ta_order", re.compile(r"(?:இடைக்கால\s+உத்தரவு|நீதிமன்ற\s+உத்தரவு|இவ்வாறு\s+உத்தரவிடப்படுகிறது|அடுத்த\s+விசாரணை)", re.U), 2.5),
        ("hi_order", re.compile(r"(?:अंतरिम\s+आदेश|न्यायालय\s+आदेश|एतद्द्वारा\s+आदेश\s+दिया\s+जाता\s+है|अग्रिम\s+सुनवाई)", re.U), 2.5),
    ],
    LegalDocumentType.JUDGMENT: [
        ("en_judgment_heading", re.compile(r"\b(?:JUDGMENT|REPORTABLE|CONCLUDING\s+OBSERVATIONS|JUDGMENT\s+PRONOUNCED)\b", re.I), 2.3),
        ("en_judgment_reasoning", re.compile(r"\b(?:WE\s+HOLD\s+THAT|APPEAL\s+IS\s+(?:ALLOWED|DISMISSED)|WRIT\s+PETITION\s+IS\s+(?:ALLOWED|DISMISSED)|CONVICTED\s+AND\s+SENTENCED|ACQUITTED|FOR\s+THE\s+REASONS\s+STATED)\b", re.I), 2.0),
        ("ta_judgment", re.compile(r"(?:தீர்ப்பு|நீதிமன்றத்\s+தீர்ப்பு|தீர்ப்பளிக்கப்படுகிறது|மேல்முறையீடு\s+தள்ளுபடி|அனுமதிக்கப்படுகிறது)", re.U), 2.4),
        ("hi_judgment", re.compile(r"(?:निर्णय|अंतिम\s+निर्णय|अपील\s+(?:स्वीकार|खारिज)\s+की\s+जाती\s+है|दोषसिद्ध|बरी\s+किया\s+जाता\s+है)", re.U), 2.4),
    ],
    LegalDocumentType.ACT: [
        ("en_act_heading", re.compile(r"\b(?:AN\s+ACT\s+TO|BE\s+IT\s+ENACTED\s+BY\s+PARLIAMENT|SHORT\s+TITLE\s+AND\s+COMMENCEMENT|IN\s+THE\s+FIRST\s+SCHEDULE)\b", re.I), 2.8),
        ("ta_act", re.compile(r"(?:சட்டமன்றத்தால்\s+இயற்றப்பட்ட|குறுந்தலைப்பு\s+மற்றும்\s+தொடக்கம்)", re.U), 2.8),
        ("hi_act", re.compile(r"(?:संसद\s+द्वारा\s+अधिनियमित|संक्षिप्त\s+नाम\s+और\s+प्रारंभ)", re.U), 2.8),
    ],
}

_SUBJECT_AREA_KEYWORDS: list[tuple[str, re.Pattern]] = [
    ("Constitutional Law", re.compile(r"\b(?:Constitution|Article\s+\d+|Fundamental\s+Right|Writ)\b|அரசியலமைப்பு|संविधान|अनुच्छेद", re.I | re.U)),
    ("Criminal Law", re.compile(r"\b(?:Penal\s+Code|IPC|CrPC|BNS|Bail|Accused|Conviction|FIR)\b|தண்டனை|குற்றவியல்|பிணை|दंड\s+संहिता|जमानत|आपराधिक", re.I | re.U)),
    ("Contract & Commercial Law", re.compile(r"\b(?:Contract|Agreement|Indemnity|Arbitration|Damages|Breach)\b|ஒப்பந்தம்|உடன்படிக்கை|अनुबंध|करार|मध्यस्थता", re.I | re.U)),
    ("Family Law", re.compile(r"\b(?:Marriage|Divorce|Custody|Maintenance|Alimony)\b|திருமணம்|மணமுறிவு|विवाह|तलाक|भरण-पोषण", re.I | re.U)),
    ("Property & Land Law", re.compile(r"\b(?:Property|Title|Sale\s+Deed|Lease|Possession|Partition)\b|சொத்து|குத்தகை|கிரயம்|संपत्ति|भूमि|विक्रय", re.I | re.U)),
    ("Taxation & Corporate Law", re.compile(r"\b(?:Income\s+Tax|GST|Assessment|Tribunal|Company|Shareholder)\b|வரி|कर\s+निर्धारण", re.I | re.U)),
]


class MultilingualClassificationService:
    """Classify multilingual Indian legal documents and extract structured metadata."""

    MIN_CLASSIFICATION_SCORE = 1.8
    UNCERTAIN_MARGIN = 0.6

    def classify(
        self,
        title: str,
        text: str,
        entities: Optional[Iterable[ExtractedEntity]] = None,
    ) -> ClassificationResult:
        combined = f"{title or ''}\n{(text or '')[:12000]}".strip()
        if not combined or len(combined) < 20:
            return ClassificationResult(
                document_type=LegalDocumentType.UNCLASSIFIED,
                confidence=0.0,
                classification_method="rule-based",
                classification_status="unclassified",
                indicators=["insufficient_text"],
            )

        scores: dict[LegalDocumentType, float] = {t: 0.0 for t in _DOC_TYPE_RULES}
        matched_indicators: dict[LegalDocumentType, list[str]] = {t: [] for t in _DOC_TYPE_RULES}

        title_text = title or ""
        for doc_type, rules in _DOC_TYPE_RULES.items():
            for label, pattern, weight in rules:
                if pattern.search(title_text):
                    scores[doc_type] += weight * 1.15
                    matched_indicators[doc_type].append(f"title:{label}")
                elif pattern.search(combined):
                    scores[doc_type] += weight
                    matched_indicators[doc_type].append(f"text:{label}")

        # Entity context boost (supports judgment/order/petition/appeal only modestly)
        ent_list = list(entities or [])
        ent_types = {e.entity_type for e in ent_list}
        if "JUDGE" in ent_types and "COURT" in ent_types:
            scores[LegalDocumentType.JUDGMENT] += 0.6
            scores[LegalDocumentType.ORDER] += 0.5
        if "CITATION" in ent_types:
            scores[LegalDocumentType.JUDGMENT] += 0.6

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        best_type, best_score = ranked[0]
        second_type, second_score = ranked[1]

        score_dict = {t.value: s for t, s in ranked if s > 0}

        if best_score < self.MIN_CLASSIFICATION_SCORE:
            # Weak/non-specific legal indicators -> unclassified (not forced to judgment!)
            return ClassificationResult(
                document_type=LegalDocumentType.UNCLASSIFIED,
                confidence=round(min(0.45, best_score / 4.0), 3),
                classification_method="rule-based",
                classification_status="unclassified",
                indicators=matched_indicators.get(best_type, []) or ["no_strong_type_indicators"],
                scores=score_dict,
            )

        margin = best_score - second_score
        # Calibrate confidence honestly (max 0.92 for rule-based)
        raw_conf = min(0.92, 0.45 + (best_score / 10.0) + min(0.20, margin / 6.0))
        is_uncertain = margin < self.UNCERTAIN_MARGIN and second_score >= self.MIN_CLASSIFICATION_SCORE

        # Special rule: if PETITION vs JUDGMENT or APPEAL vs JUDGMENT tie closely because a petition cites a judgment
        if is_uncertain and best_type == LegalDocumentType.JUDGMENT and second_type in (
            LegalDocumentType.PETITION,
            LegalDocumentType.APPEAL,
            LegalDocumentType.ORDER,
        ):
            status = "uncertain"
        else:
            status = "uncertain" if is_uncertain else "classified"

        return ClassificationResult(
            document_type=best_type,
            confidence=round(raw_conf, 3),
            classification_method="rule-based",
            classification_status=status,
            indicators=matched_indicators[best_type],
            scores=score_dict,
        )

    def extract_metadata(
        self,
        title: str,
        text: str,
        source_language: str,
        classification: ClassificationResult,
        entities: Iterable[ExtractedEntity],
    ) -> dict:
        """
        Assemble structured metadata strictly from extracted text & entities.
        Never fabricates missing fields (missing values remain None).
        """
        ent_list = list(entities)

        def _first(etype: str) -> Optional[str]:
            candidates = [e for e in ent_list if e.entity_type == etype]
            if not candidates:
                return None
            candidates.sort(key=lambda e: (e.is_uncertain, -(e.confidence_score or 0.0)))
            return candidates[0].entity_text

        def _all(etype: str, limit: int = 25) -> list[str]:
            seen: list[str] = []
            for e in ent_list:
                if e.entity_type == etype and e.entity_text not in seen:
                    seen.append(e.entity_text)
                if len(seen) >= limit:
                    break
            return seen

        case_numbers = _all("CASE_NUMBER", limit=5)
        petition_or_appeal_no = next(
            (cn for cn in case_numbers if re.search(r"(?:writ|petition|appeal|slp|ரிட்|மேல்முறையீடு|रिट|अपील)", cn, re.I | re.U)),
            case_numbers[0] if case_numbers and classification.document_type in (
                LegalDocumentType.PETITION, LegalDocumentType.APPEAL
            ) else None,
        )

        subject_area = None
        sample = f"{title or ''}\n{(text or '')[:8000]}"
        for area, pat in _SUBJECT_AREA_KEYWORDS:
            if pat.search(sample):
                subject_area = area
                break

        return {
            "document_title": title or None,
            "document_type": classification.document_type.value,
            "court_name": _first("COURT"),
            "judge_names": _all("JUDGE", limit=8),
            "case_number": case_numbers[0] if case_numbers else None,
            "petition_or_appeal_number": petition_or_appeal_no,
            "petitioner": _first("PETITIONER"),
            "respondent": _first("RESPONDENT"),
            "filing_date": _first("FILING_DATE"),
            "judgment_date": _first("JUDGMENT_DATE"),
            "acts": _all("ACT", limit=20),
            "sections": _all("SECTION", limit=30),
            "articles": _all("ARTICLE", limit=20),
            "citations": _all("CITATION", limit=20),
            "legal_institutions": _all("LEGAL_INSTITUTION", limit=10),
            "government_authorities": _all("GOVERNMENT_AUTHORITY", limit=10),
            "subject_area": subject_area,
            "source_language": source_language,
        }

    @staticmethod
    def build_metadata_audit_envelope(extracted_metadata: dict) -> dict:
        """Store original extracted snapshot alongside user corrections and audit log."""
        return {
            "extracted": extracted_metadata,
            "corrected": {},
            "effective": dict(extracted_metadata),
            "audit_trail": [],
        }

    @staticmethod
    def apply_metadata_correction(
        existing_envelope: Optional[dict],
        corrections: dict,
        actor_email: str,
    ) -> dict:
        """Record authorized metadata corrections while preserving original extracted values."""
        envelope = existing_envelope if isinstance(existing_envelope, dict) else {}
        extracted = dict(envelope.get("extracted") or {})
        corrected = dict(envelope.get("corrected") or {})
        effective = dict(envelope.get("effective") or extracted)
        audit = list(envelope.get("audit_trail") or [])

        timestamp = datetime.now(timezone.utc).isoformat()
        for key, new_val in corrections.items():
            if new_val is None:
                continue
            old_val = effective.get(key)
            if old_val != new_val:
                corrected[key] = new_val
                effective[key] = new_val
                audit.append({
                    "field": key,
                    "previous_value": old_val,
                    "new_value": new_val,
                    "original_extracted_value": extracted.get(key),
                    "corrected_by": actor_email,
                    "corrected_at": timestamp,
                })

        return {
            "extracted": extracted,
            "corrected": corrected,
            "effective": effective,
            "audit_trail": audit,
        }


multilingual_classification_service = MultilingualClassificationService()
