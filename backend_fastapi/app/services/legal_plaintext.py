"""Plain text only. Never let a malformed opening tag swallow subsequent legal prose."""
import html
import re


# Match complete markup only. Encoded, unfinished BLOCKQUOTE markers occur in
# historical reports. Feeding them back through a stateful HTML parser can lose pages.
_TAG = re.compile(
    r"""</?([a-zA-Z][\w:-]*)(?:\s+[\w:.-]+\s*=\s*(?:"[^"<>]*"|'[^'<>]*'|[^\s<>]+))*\s*/?>"""
)
_BLOCKS = {"p", "div", "li", "tr", "section", "article", "pre", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"}
_HIDDEN = re.compile(r"<(script|style|iframe|template|noscript)\b[^<>]*>.*?</\1\s*>|<!--.*?-->", re.I | re.S)


def _separator(match):
    tag = match[1].lower()
    if tag in _BLOCKS or tag == "br":
        return "\n"
    return " " if tag in {"th", "td"} else ""


def plain(value, *, inline=False):
    if not value:
        return value
    text = value
    for _ in range(3):
        cleaned = _TAG.sub(_separator, _HIDDEN.sub("", text)) if "<" in text else text
        if "&" in cleaned:
            cleaned = html.unescape(cleaned)
        if cleaned == text:
            break
        text = cleaned
    text = re.sub(r"</?blockquote\b(?=[ \t]*\n|\s+[A-Z])", "", text, flags=re.I)
    if inline:
        return " ".join(text.split())
    text = re.sub(r"[ \t\xa0]+\n", "\n", text.replace("\r\n", "\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()
