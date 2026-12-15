"""
Indian Kanoon API Service
All document endpoints require POST (not GET).
Docs: https://api.indiankanoon.org/documentation/
"""

import re
import base64
import html
from app.services.ik_transport import request, SourceUnavailable


def _citation(data):
    value = data.get("citation") or data.get("citations") or ""
    if isinstance(value,list):
        value = ", ".join(x for x in value if isinstance(x,str))
    return _strip_html(value) if isinstance(value,str) else ""


def search_judgments(query, page_num=0, *, report_failure=False):
    if not 0 <= page_num < 1000 or re.search(r"(?i)\bmaxpages\s*[:=]", query):
        raise ValueError("Invalid provider page")
    try:
        data = request("search/", {"formInput": query, "pagenum": str(page_num)})
        docs = data.get("docs", [])
        if not isinstance(docs,list) or (not docs and "no matching" not in str(data.get("found","")).lower()):
            raise SourceUnavailable("sourceUnavailable")
        results = []
        for doc in docs:
            if not isinstance(doc, dict) or not all(isinstance(doc.get(k) or "", str) for k in ("title", "docsource", "headline")):
                continue
            tid = str(doc.get("tid",""))
            if not re.fullmatch("[1-9][0-9]*",tid):
                continue
            published = str(doc.get("publishdate") or "")
            results.append(dict(title=html.unescape(_strip_html(doc.get("title") or "")),
                court=doc.get("docsource") or "", date=published, year=_extract_year(published),
                citation=_citation(doc), doc_id=tid, document_url=f"https://indiankanoon.org/doc/{tid}/",
                snippet=html.unescape(_strip_html(doc.get("headline") or "")), docsize=doc.get("docsize"),
                provider_range=data.get("found")))
        if docs and not results:
            raise SourceUnavailable("sourceUnavailable")
        return results
    except SourceUnavailable:
        if report_failure:
            raise
        return []


def fetch_document_metadata(doc_id, *, report_failure=False):
    tid = str(doc_id)
    if not re.fullmatch("[1-9][0-9]*",tid):
        return None
    try:
        data = request(f"doc/{tid}/")
        if str(data.get("tid",tid)) != tid or not isinstance(data.get("doc"),str):
            raise SourceUnavailable("sourceUnavailable")
        text = _clean_judgment_html(data["doc"])
        published = str(data.get("publishdate") or "")
        return dict(doc_id=tid, title=html.unescape(_strip_html(data.get("title") or "")),
                    court=data.get("docsource") or "", date=published, year=_extract_year(published),
                    citation=_citation(data), judges=_extract_bench_from_text(text),
                    author=_extract_author_from_text(text), judgment_text=text, tags="",
                    document_url=f"https://indiankanoon.org/doc/{tid}/", snippet=text[:400])
    except SourceUnavailable:
        if report_failure:
            raise
        return None


def fetch_document_text(doc_id):
    return (fetch_document_metadata(doc_id) or {}).get("judgment_text", "")


def fetch_document_pdf_bytes(doc_id):
    if not re.fullmatch("[1-9][0-9]*",str(doc_id)):
        return None
    try:
        payload = request(f"origdoc/{doc_id}/")
        data = base64.b64decode(payload.get("doc") or "")
        return data if data.startswith(b"%PDF-") else None
    except (ValueError, TypeError, SourceUnavailable):
        return None


def _strip_html(html: str) -> str:
    """Remove all HTML tags."""
    return re.sub(r"<[^>]+>", "", html or "").strip()


def _clean_judgment_html(html: str) -> str:
    """
    Convert IK judgment HTML to clean readable plain text.
    Preserves paragraph breaks and removes navigation/header noise.
    """
    if not html:
        return ""

    # Replace block elements with newlines before stripping
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    text = re.sub(r"</p>|</div>|</li>|</tr>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)

    # Decode common HTML entities
    text = (text
            .replace("&nbsp;", " ")
            .replace("&amp;", "&")
            .replace("&lt;", "<")
            .replace("&gt;", ">")
            .replace("&quot;", '"')
            .replace("&#39;", "'"))

    # Collapse excessive blank lines
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    # Collapse excessive spaces
    text = re.sub(r"[ \t]{3,}", "  ", text)

    return text.strip()


# ── Metadata helpers ──────────────────────────────────────────────────────────

def _extract_year(date_str: str) -> int | None:
    if not date_str:
        return None
    for part in re.split(r"[\s\-/]", date_str):
        if len(part) == 4 and part.isdigit():
            return int(part)
    return None


def _extract_bench_from_text(text: str) -> str:
    """Extract bench/judges line from cleaned judgment text."""
    m = re.search(r"Bench\s*:\s*(.+)", text[:2000], re.IGNORECASE)
    if m:
        return m.group(1).strip()[:200]
    m = re.search(r"(?:BEFORE|CORAM)\s*:?\s*(.+)", text[:2000], re.IGNORECASE)
    if m:
        return m.group(1).strip()[:200]
    return ""


def _extract_author_from_text(text: str) -> str:
    """Extract author/judge who wrote the judgment."""
    m = re.search(r"Author\s*:\s*(.+)", text[:2000], re.IGNORECASE)
    if m:
        return m.group(1).strip()[:100]
    return ""
