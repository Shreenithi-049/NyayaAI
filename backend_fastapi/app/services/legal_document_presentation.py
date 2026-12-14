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
    r"^(?:[Tt]he\s+)?[A-Z][A-Za-z.-]+(?:\s+(?:[A-Z][A-Za-z.-]+|and|of|the|from|for|to|in|&|\([A-Z][A-Za-z.-]+\))){0,14}"
    r"\s+(?:Act|Code|Ordinance|Rules|Regulations|Constitution)"
    r"(?:(?:,\s*|\s+)\d{4})?$"
)
_SHORT_NAMES = {"IPC", "CrPC", "CPC", "IEA", "NDPS", "POCSO", "PMLA", "IT Act", "GST Act", "RTI Act", "MV Act",
                "Constitution of India"}


def is_generated_copy(text):
    return (text or "").lstrip().startswith(_GENERATED_HEADER)


def clean_overview(value, title=None):
    if not value or is_generated_copy(value):
        return None
    value = value.strip()
    if title and value.startswith(title + "\n"):
        value = value[len(title):].strip()
    return value if value and value != title else None


def fact_excerpt(facts, source):
    """Resolve a contents entry only when its exact heading recurs in the text."""
    lines = [line.strip() for line in (facts or "").splitlines() if line.strip()]
    if not lines or not all(re.search(r"\.{4,}\s*\d+$", line) for line in lines):
        return facts
    heading = lines[0].split("....", 1)[0].strip()
    match = re.search(r"(?m)^[ \t]*" + re.escape(heading) + r"[ \t]*$", source)
    if not match:
        return None
    passage = source[match.end():].strip()[:2000]
    boundary = re.search(r"(?<=[.!?])\s+(?=\d+[.)]\s)", passage)
    return passage[:boundary.start()].strip() if boundary else None


def document_text(doc):
    excerpt = None
    for value in (doc.judgment_text, doc.extracted_text):
        text = (value or "").strip()
        if not text:
            continue
        if not is_generated_copy(text):
            return text, "document"
        marker = _FULL_TEXT_HEADING.search(text)
        if marker and text[marker.end():].strip():
            excerpt = excerpt or text[marker.end():].strip()
    if excerpt:
        return excerpt, "excerpt"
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
        key = re.sub(r"^the ", "", value.casefold())
        if value and key not in seen and (
            _IDENTIFIER.match(value) or value in _SHORT_NAMES or (
                _NAMED_ACT.fullmatch(value) and not re.search(r"\bany\s+(?:other\s+)?act\b", value, re.I)
            )
        ):
            seen.add(key)
            identifier = re.fullmatch(r"(section|article|rule|clause|schedule|regulation) (\d+[A-Za-z]*(?:\(\w+\))*)", value, re.I)
            if identifier:
                references.append({"reference": value, "kind": identifier[1].lower(), "number": identifier[2]})
            else:
                references.append({"reference": value, "reference_label": value})
    return references[:40]
