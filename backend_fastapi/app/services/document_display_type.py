"""Derive display-only document types without modifying indexed categories."""

import re

_CAPTION = re.compile(r"\s(?:v\.?|vs\.?|versus)\s", re.IGNORECASE)
_PROVISION = re.compile(
    r"^(?:section|article|rule|regulation|clause|schedule)\s+[\w()/-]+(?:\s*\([\w]+\))*\s+(?:in|of)\s+",
    re.IGNORECASE,
)
_HEADING_TYPES = (
    (r"^(?:civil |criminal |regular |second )*appeal\b", "appeal"),
    (r"^(?:interim |final |court )?order(?:$|\s+(?:dated|in|on)\b)", "order"),
    (r"^(?:first information report|f\.?i\.?r\.?)\b", "fir"),
    (r"^(?:writ |bail |review )?petition\b", "petition"),
    (r"^(?:contract|agreement|lease deed|sale deed|memorandum of understanding)\b", "contract"),
    (r"^legal notice\b", "legal_notice"),
)
_ACT = re.compile(r"(?:\b(?:act|code|constitution|ordinance)\b[, ]+\d{4}\s*$|^constitution of india$)", re.IGNORECASE)
_REFINED = {
    "act", "appeal", "contract", "fir", "judgment", "legal_notice", "order", "petition", "statutory_provision",
}


def display_document_type(title, category=None, document_type=None, court=None):
    title = (title or "").strip()
    category = (category or "").casefold()
    refined = (document_type or "").casefold()
    if _PROVISION.match(title):
        return "statutory_provision"
    if not _CAPTION.search(title) and _ACT.search(title):
        return "act"
    if category == "act":
        return "act"
    # A title beginning with a pleading or FIR label can still be a court decision.
    if refined in {"judgment", "order"}:
        return refined
    if refined in _REFINED:
        return refined
    for pattern, label in _HEADING_TYPES:
        if re.match(pattern, title, re.IGNORECASE):
            return label
    if _CAPTION.search(title):
        return "judgment"
    if category == "landmark_case":
        return "judgment"
    if category == "judgment" and re.search(r"\bcourt\b|\btribunal\b", court or "", re.IGNORECASE):
        return "judgment"
    return "unclassified"
