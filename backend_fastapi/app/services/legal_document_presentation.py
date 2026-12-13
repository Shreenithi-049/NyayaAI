"""Read-only legal document presentation derived from stored source material."""

import re

from app.services.case_processing_service import extract_acts_sections

STATUTORY_TYPES = {"act", "statutory_provision"}
COURT_TYPES = {"judgment", "order", "appeal"}
_GENERATED_HEADER = "NyayaAI Legal Intelligence Platform"
_FULL_TEXT_HEADING = re.compile(r"^COMPLETE JUDGMENT TEXT\s*$", re.MULTILINE)
_PROVISION = re.compile(
    r"^(?P<kind>section|article|rule|regulation|clause|schedule)\s+"
    r"(?P<number>[\w/-]+(?:\([\w]+\))*)\s+(?:in|of)\s+(?P<act>.+)$",
    re.IGNORECASE,
)
_IDENTIFIER = re.compile(
    r"^(?:(?:sub[- ]?)?sections?|articles?|rules?|regulations?|clauses?|schedules?)\s+"
    r"[0-9]+[A-Za-z]*(?:\s*\([\w]+\))*(?=\s|$)|^Order\s+[IVXLCDM0-9]+\s+Rule\s+\d+",
    re.IGNORECASE,
)
_NAMED_ACT = re.compile(
    r"^(?:the\s+)?[A-Z][^\r\n]{2,115}\b(?:Act|Code|Ordinance|Rules|Regulations|Constitution)"
    r"(?:(?:,\s*|\s+)\d{4})?$"
)
_SHORT_NAMES = {"IPC", "CrPC", "CPC", "IEA", "NDPS", "POCSO", "PMLA", "IT Act", "GST Act", "RTI Act", "MV Act",
                "Constitution of India"}


def is_generated_copy(text):
    return (text or "").lstrip().startswith(_GENERATED_HEADER)


def document_text(doc):
    for value in (doc.judgment_text, doc.extracted_text):
        text = (value or "").strip()
        if not text:
            continue
        if not is_generated_copy(text):
            return text, "document"
        marker = _FULL_TEXT_HEADING.search(text)
        if marker and text[marker.end():].strip():
            return text[marker.end():].strip(), "excerpt"
    text = (doc.description or "").strip()
    return ("" if is_generated_copy(text) else text), "excerpt"


def legal_references(title, text, stored):
    provision = _PROVISION.fullmatch((title or "").strip())
    references = []
    if provision:
        info = provision.groupdict()
        references.extend([
            {"reference": f"{info['kind']} {info['number']}", "kind": info["kind"].lower(), "number": info["number"]},
            {"reference": info["act"], "reference_label": info["act"]},
        ])
        return references

    # Keep a comma-bound year attached to its Act and reject unstructured phrases.
    values = re.split(r";|\n|,(?!\s*\d{4}\b)", ";".join(filter(None, (stored, extract_acts_sections(text)))))
    seen = set()
    for value in values:
        value = re.sub(r"\s+", " ", value).strip(" ,.:")
        if value and value.casefold() not in seen and (
            _IDENTIFIER.match(value) or _NAMED_ACT.fullmatch(value) or value in _SHORT_NAMES
        ):
            seen.add(value.casefold())
            references.append({"reference": value, "reference_label": value})
    return references[:40]
