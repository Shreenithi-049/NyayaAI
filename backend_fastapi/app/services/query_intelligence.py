"""Topic-independent retrieval plans and evidence scoring. No generated legal assertions."""
from dataclasses import dataclass
from difflib import SequenceMatcher, get_close_matches
from collections import Counter
import re
import unicodedata

from app.services.legal_document_presentation import COURT_TYPES

_TAG = re.compile(r"<[^>]+>")
_REFERENCE = re.compile(r"(section|sec\.?|article|art\.?|சரத்து|பிரிவு|உறுப்புரை|धारा|अनुच्छेद)\s*(\d+[a-z]*(?:\(\w+\))*)", re.I)
_CITATION = re.compile(
    r"\b(?:air\s*\d{4}\s*(?:supreme court|[a-z]{2,10})\s*\d+|"
    r"\d{4}\)?\s+(?:insc|air|\d+\s+scc|scc\s+online\s+\w+)\s+\d+|"
    r"[a-z]{4}\d{12})\b", re.I)
_NUMBER = re.compile(r"\b(?:no\.?|number)\s*[:#-]?\s*(\d+)\s*(?:of|/|-)\s*(\d{4})\b", re.I)
_STOP = set("a an the of and or to for my on in is are i what how can me about with law laws legal case cases judgment judgments court decisions please help advice".split())
_SPLIT = re.compile(r"[;?!।\n]+|\s+(?:and|also|और|तथा|மற்றும்|மேலும்)\s+", re.I)


def normalize(value):
    value = unicodedata.normalize("NFKC", _TAG.sub("", str(value or ""))).casefold()
    return " ".join(value.split())


def compact(value):
    return "".join(c for c in normalize(value).replace("supreme court", "sc") if c.isalnum())


def words(value):
    return {w for w in re.findall(r"[\w\u0900-\u097f\u0b80-\u0bff]+", normalize(value))
            if len(w) > 1 and w not in _STOP}


def expansions(plan, vocabulary):
    """Bound edit-distance correction and romanization to uncertain inputs."""
    if plan.strategy not in ("semantic", "multiple") or len(plan.query) > 240:
        return []
    tokens = sorted(words(plan.query) - vocabulary)
    corrected = plan.query
    for token in tokens[:6]:
        if len(token) >= 6 and token.isalpha():
            matches = get_close_matches(token, vocabulary, n=2, cutoff=.86)
            if len(matches) == 1:
                corrected = re.sub(r"\b" + re.escape(token) + r"\b", matches[0], corrected)
    if corrected != plan.query:
        return [corrected]
    # Use both script hypotheses only for short, unfamiliar Latin phrases.
    if (plan.query.isascii() and 3 <= len(tokens) <= 12 and len(tokens) >= .8 * len(words(plan.query))
            and not any(c.isdigit() for c in plan.query)):
        from app.services.transliteration_service import transliterate
        alternatives = [transliterate(plan.query, lang) for lang in ("ta", "hi")]
        return [item["transliterated_text"] for item in alternatives if item["success"]]
    return []


def evidence_terms(rows):
    """Return recurring search hints with provenance, never inferred provisions."""
    sources = {}
    counts = Counter()
    for row in rows[:6]:
        text = row.get("matched_snippet") or row.get("description") or ""
        for term in sorted(words(text)):
            if len(term) >= 6 and term.isalpha():
                counts[term] += 1
                sources.setdefault(term, []).append(row["doc_id"])
    return [{"term": term, "sources": sources[term]} for term, n in counts.most_common(6) if n >= 2]


def references(text):
    return {("article" if kind.casefold().startswith(("art", "சரத்து", "உறுப்புரை", "अनुच्छेद")) else "section",
             number.casefold()) for kind, number in _REFERENCE.findall(text)}


@dataclass(frozen=True)
class QueryPlan:
    query: str
    parts: tuple
    citation: str
    number: tuple
    provisions: frozenset
    court: str
    start: int
    end: int
    decisions: bool
    caption: bool
    ambiguous: bool

    @property
    def strategy(self):
        if self.ambiguous:
            return "clarify"
        if self.citation or self.number:
            return "identifier"
        if self.caption:
            return "caption"
        if self.provisions:
            return "provision"
        return "multiple" if self.parts else "semantic"


def understand(query, courts=(), *, court="", start=0, end=9999, decisions=False):
    q = normalize(query)
    citation = _CITATION.search(q)
    number = _NUMBER.search(q)
    before = re.search(r"\b(?:before|prior to)\s+(\d{4})\b", q)
    after = re.search(r"\b(?:after|since|from)\s+(\d{4})\b", q)
    year = re.search(r"\b(?:decided in|during|year|in)\s+(\d{4})\b", q)
    interval = re.search(r"\b(\d{4})\s*(?:-|to|through|and)\s*(\d{4})\b", q)
    if interval:
        start, end = max(start, int(interval[1])), min(end, int(interval[2]))
    if before:
        end = min(end, int(before[1]) - 1)
    if after:
        start = max(start, int(after[1]) + int(after[0].startswith("after")))
    if year and not citation:
        start, end = max(start, int(year[1])), min(end, int(year[1]))
    observed = [normalize(c) for c in courts if c and re.search(r"\bcourt\b|\btribunal\b", normalize(c))]
    court = normalize(court) or max((c for c in observed if c in q), key=len, default="")
    if not court and "supreme court" in q:
        court = "supreme court"
    caption = bool(re.search(r"\s(?:vs?\.?|versus|बनाम|எதிர்)\s", q))
    clauses = [p.strip() for p in _SPLIT.split(query) if len(words(p)) >= 2]
    parts = tuple(dict.fromkeys(clauses))[:3] if len(clauses) > 1 and not caption else ()
    decisions = decisions or bool(re.search(r"\b(?:judgments?|precedents?|rulings?|case law)\b|தீர்ப்ப|निर्णय", q))
    ambiguous = (not words(q) and not court) or start > end or not any(c.isalpha() for c in q)
    return QueryPlan(q, parts, compact(citation[0]) if citation else "",
                     number.groups() if number else (), frozenset(references(q)), court, start, end,
                     decisions, caption, ambiguous)


def score(plan, row, semantic, mini=0.0):
    """Apply hard constraints before ranking. Return None when evidence is inadequate."""
    if plan.ambiguous:
        return None
    title = normalize(row.get("title"))
    court = normalize(row.get("court"))
    year = row.get("year")
    if plan.court and plan.court not in court:
        return None
    if (plan.start or plan.end != 9999) and (not year or not plan.start <= int(year) <= plan.end):
        return None
    if plan.decisions and row.get("display_document_type") not in COURT_TYPES:
        return None
    header = normalize(row.get("header"))
    snippet = normalize(row.get("matched_snippet") or row.get("description"))
    if plan.citation:
        ids = [compact(row.get("citation")), compact(row.get("case_number"))]
        if plan.citation not in ids and not any(compact(m[0]) == plan.citation for m in _CITATION.finditer(header)):
            return None
        return 3.0, "citation"
    if plan.number:
        numbers = _NUMBER.findall(" ".join((title, normalize(row.get("case_number")), header)))
        if plan.number not in numbers:
            return None
        return 3.0, "case_number"
    if plan.provisions:
        hits = plan.provisions & references(title)
        if not hits and not plan.provisions.intersection(references(snippet + " " + header)):
            return None
        qualifiers = words(_REFERENCE.sub("", plan.query)) - {"act", "code", "under", "explain"}
        # A translated article reference may have no overlapping words beyond its number.
        cross_script_article = (any(kind == "article" for kind, _ in plan.provisions)
                                and not plan.query.isascii() and (title + snippet).isascii())
        if (qualifiers and not qualifiers.intersection(words(title + " " + snippet))
                and semantic < .52 and not cross_script_article):
            return None
        coverage = len(qualifiers & words(title)) / max(1, len(qualifiers))
        return (2 if hits else 1) + .45 * coverage + .25 * semantic, "provision"
    terms = words(plan.query)
    title_terms = words(title)
    coverage = len(terms & title_terms) / max(1, len(terms))
    if title and (plan.query == title or (len(plan.query) >= 5 and plan.query in title)):
        return 2.5 + coverage / 10, "title"
    if plan.caption:
        parties = re.split(r"\s(?:vs?\.?|versus|बनाम|எதிர்)\s", plan.query)
        if not all(words(p) & title_terms or any(get_close_matches(w, title_terms, n=1, cutoff=.84)
                   for w in words(p) if len(w) >= 5) for p in parties):
            return None
        return 1 + coverage, "caption"
    if plan.court and not words(plan.query.replace(plan.court, "")):
        return 1, "court"
    overlap = len(terms & words(title + " " + snippet)) / max(1, len(terms))
    fuzzy = 0.0
    if 4 <= len(plan.query) <= 110 and title:
        fuzzy = SequenceMatcher(None, plan.query, title[:180]).ratio()
        if fuzzy >= .84:
            return 1 + fuzzy, "approximate_title"
    # A named case with a topic qualifier should outrank passing mentions.
    tokens = plan.query.split()
    if .6 <= coverage < 1 and len(terms) >= 3 and any(
            len(words(a + " " + b)) == 2 and a + " " + b in title
            for a, b in zip(tokens, tokens[1:])):
        return 1 + .5 * coverage + .25 * semantic, "title_phrase"
    if coverage == 1 and terms:
        return 1 + max(semantic, mini), "title_terms"
    if semantic < .50 and mini < .48 and not (overlap >= .5 and (semantic >= .39 or mini >= .32)):
        return None
    return .78 * semantic + .22 * max(0, mini) + .14 * coverage + .08 * overlap, "hybrid"


def provision_offset(text, provisions):
    """Find the actual reference, including when the query uses another script."""
    for match in _REFERENCE.finditer(text or ""):
        if references(match[0]) & provisions:
            return match.start()
    return None


def result_identity(row):
    url = row.get("source_url") or row.get("document_url") or ""
    source = re.search(r"/doc/([0-9]+)", url)
    key = source[1] if source else row.get("external_id") or row.get("doc_id")
    if key and re.fullmatch("[0-9]+", str(key)):
        return ("ik", str(key).lstrip("0"))
    return ("other", url or key or row.get("document_id") or normalize(row.get("title")))


def merge_research(local, remote, limit):
    # Prefer the indexed record and its provenance when both sources return it.
    unique = {}
    for row in [*local, *remote]:
        unique.setdefault(result_identity(row), row)
    return sorted(unique.values(), key=lambda row: -row["retrieval_score"])[:limit]


def rank(plan, rows, limit, mini=None, eligible=None):
    ranked = []
    for row in rows:
        match = score(plan, row, row.get("similarity_score", 0), (mini or {}).get(row.get("document_id"), 0))
        if match:
            value, reason = match
            ranked.append((value, {**row, "match_kind": reason, "retrieval_score": round(value, 5)}))
    ranked.sort(key=lambda pair: -pair[0])
    best = None
    result, seen = [], set()
    for value, item in ranked:
        if best is not None and value < best - (.35 if best >= 1 else .105):
            break
        key = result_identity(item)
        if key in seen or (eligible and not eligible(item)):
            continue
        if best is None:
            best = value
        seen.add(key)
        result.append(item)
        if len(result) >= limit:
            break
    return result[:limit]
