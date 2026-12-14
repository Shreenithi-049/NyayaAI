"""Preserve legal references and apply a versioned terminology glossary."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings
from app.services.translation_service import LANGUAGE_TAGS, TranslationUnavailable

_DEFAULT_GLOSSARY = (
    {"en": "burden of proof", "ta": "நிரூபிக்கும் பொறுப்பு", "hi": "प्रमाण का भार"},
    {"en": "natural justice", "ta": "இயற்கை நீதி", "hi": "प्राकृतिक न्याय"},
    {"en": "fundamental rights", "ta": "அடிப்படை உரிமைகள்", "hi": "मौलिक अधिकार"},
    {"en": "interim order", "ta": "இடைக்கால உத்தரவு", "hi": "अंतरिम आदेश"},
)

_REFERENCES = re.compile(
    r"(?:₹|Rs\.?|INR|USD|\$)\s*\d[\d,]*(?:\.\d+)?(?:/-)?"
    r"|(?m:^[ \t]*\d+(?:\.\d+)*[.)](?=\s))"
    r"|\((?:[a-z]|[ivxlcdm]+|\d{1,3}[A-Za-z]?)\)"
    r"|https?://[^\s<>]+?(?=[.,;:!?)}\]]*(?:\s|$)|[<>])"
    r"|\b(?:AIR\s+\d{4}\s+[A-Z]{2,8}\s+\d+|\d{4}\s+SCC\s+OnLine\s+[A-Z]{2,8}\s+\d+"
    r"|\(?\d{4}\)?\s+\d+\s+SCC\s+\d+|\d{4}\s+INSC\s+\d+)\b"
    r"|(?<!\w)(?i:sub[- ]?sections?|sections?|articles?|rules?|clauses?|orders?|sec\.?|art\.?|"
    r"பிரிவு|பிரிவுகள்|உட்பிரிவு|உறுப்புரை|धारा|उपधारा|अनुच्छेद|नियम)\s+"
    r"\d+[A-Za-z]*(?:\s*\([\w]+\))*"
    r"|(?<!\w)(?i:(?:W\.?\s*P\.?|S\.?\s*L\.?\s*P\.?|C\.?\s*A\.?|F\.?\s*I\.?\s*R\.?|"
    r"Civil Appeal|Criminal Appeal|Writ Petition|Case|Document)(?:\s*\(C(?:rl)?\))?"
    r"\s*(?:No\.?|Number|ID)\s*[:#]?\s*)[A-Z0-9][A-Z0-9./-]*(?:\s+(?i:of)\s+\d{4})?"
    r"|\b[A-Z]{4}[0-9]{12}\b"
    r"|\b\d{1,4}([/.-])\d{1,2}\1\d{2,4}\b"
    r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?i:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|"
    r"Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\.?[,]?\s+\d{4}\b"
    r"|(?m:^(?:Petitioner|Respondent|Appellant|Plaintiff|Defendant|Judge|Coram)\s*:[^\r\n]+)"
    r"|(?:(?:Hon['’]ble\s+)?Justice|Judge)\s+(?:[A-Z](?:\.[ ]?)*\.?\s*)?[A-Z][a-z]+"
    r"(?:[ -][A-Z][a-z]+){0,3}"
)


def reference_terms(text):
    return list(dict.fromkeys(match.group() for match in _REFERENCES.finditer(text)))


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def serialized(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class Glossary:
    entries: tuple
    version: str


def load_glossary():
    path = get_settings().TRANSLATION_GLOSSARY_PATH
    try:
        if path:
            with Path(path).open(encoding="utf-8") as file:
                raw = json.load(file)
        else:
            raw = {"version": "1", "entries": _DEFAULT_GLOSSARY}
        version, entries = raw["version"], raw["entries"]
        if not isinstance(version, str) or not version or not isinstance(entries, (list, tuple)) or len(entries) > 200:
            raise ValueError
        for entry in entries:
            if set(entry) != set(LANGUAGE_TAGS) or any(
                not isinstance(term, str) or not term.strip() or len(term) > 120 for term in entry.values()
            ):
                raise ValueError
        for language in LANGUAGE_TAGS:
            if len({entry[language].casefold() for entry in entries}) != len(entries):
                raise ValueError
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise TranslationUnavailable("Legal translation glossary is invalid or unavailable.") from None
    return Glossary(tuple(entries), digest(serialized(raw)))


def _literal_matches(text, phrases, flags=0):
    if not phrases:
        return ()
    alternatives = "|".join(re.escape(value) for value in sorted(phrases, key=lambda value: (-len(value), value)))
    return re.finditer(r"(?<!\w)(?:" + alternatives + r")(?!\w)", text, flags)


def legal_parts(text, source, target, glossary, protected_terms):
    """Return ordered literal and translatable spans. Literal references bypass the model."""
    exact = [(m.start(), m.end(), m.group()) for m in _REFERENCES.finditer(text)]
    exact.extend((m.start(), m.end(), m.group()) for m in _literal_matches(text, protected_terms))
    merged = []
    for start, end, _ in sorted(exact):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    exact = [(start, end, text[start:end]) for start, end in merged]
    glossary_terms = {entry[source].casefold(): entry[target] for entry in glossary.entries}
    applied = [
        (m.start(), m.end(), glossary_terms[m.group().casefold()])
        for m in _literal_matches(text, glossary_terms, re.IGNORECASE)
        if m.group().casefold() in glossary_terms
        and not any(start < m.end() and m.start() < stop for start, stop, _ in exact)
    ]
    candidates = sorted(exact + applied, key=lambda item: (item[0], -item[1]))
    parts = []
    cursor = 0
    for start, end, replacement in candidates:
        if start < cursor:
            continue
        if start > cursor:
            parts.append((True, text[cursor:start]))
        parts.append((False, replacement))
        cursor = end
    if cursor < len(text):
        parts.append((True, text[cursor:]))
    return parts
