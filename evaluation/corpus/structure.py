"""Literal digital extraction and source-linked structure. No topic model or OCR."""
from collections import Counter
import re
import unicodedata

import fitz

from common import digest, paragraph_id

NUMBER = re.compile(r"^(\d{1,3}(?:\.\d{1,3})*[.)]|\(\d{1,3}\))(?=\s|$)")
SUB = re.compile(r"^(\([a-zA-Z]\)|\([ivxlcdmIVXLCDM]+\)|[a-z]\))(?=\s|$)")
FOLIO = re.compile(r"page\s+(\d+)\s+of\s+(\d+)$", re.I)
CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def clean(line):
    # Avoid concatenating adjacent words across embedded control codes.
    def replacement(match):
        before, after = line[:match.start()], line[match.end():]
        return " " if before and after and not (before[-1].isspace() or after[0].isspace()) else ""
    line = unicodedata.normalize("NFC", CONTROLS.sub(replacement, line))
    # Preserve tab stops and potential columns. Never remove a lexical hyphen.
    return re.sub(r" {5,}", "    ", line).strip()


def lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def extract_page(page):
    tp = page.get_textpage(flags=fitz.TEXTFLAGS_TEXT)
    raw = tp.extractText()
    blocks = tp.extractBLOCKS()
    bounds, edges = [], {}
    physical = lines(raw)
    cursor = 0
    for x0, y0, x1, y1, block, _, kind in blocks:
        if kind != 0:
            continue
        parts = lines(block)
        if parts[-1] == "":
            parts.pop()
        if physical[cursor:cursor + len(parts)] != parts:
            # No guessed geometric alignment when PDF text APIs disagree.
            return raw, [], {}, ["layout_unaligned"]
        bounds.append(cursor + 1)
        if len(parts) == 1:
            height = page.cropbox.height
            if y1 <= height * .09:
                edges[cursor+1] = "header"
            elif y0 >= height * .91:
                edges[cursor+1] = "footer"
        cursor += len(parts)
    return raw, bounds, edges, []


def extract(path):
    pages, warnings = [], []
    try:
        with fitz.open(path) as pdf:
            if not pdf.is_pdf or pdf.needs_pass or not 0 < pdf.page_count <= 10000:
                return [], ["encrypted" if pdf.needs_pass else "unsupported_pdf"]
            if pdf.is_repaired:
                warnings.append("repaired_pdf")
            for index in range(pdf.page_count):
                item = dict(page=index+1, label=None, text="", warnings=[], blocks=[], edges={},
                            status="failed", removed=[], ocr_review=False)
                try:
                    page = pdf.load_page(index)
                    item["label"] = page.get_label() or None
                    raw, bounds, edges, alerts = extract_page(page)
                    item.update(text=raw, blocks=bounds, edges=edges, status="extracted",
                                warnings=alerts)
                    visible = sum(not ch.isspace() for ch in raw)
                    if not visible:
                        # A resource declaration alone does not prove visible content.
                        marked = bool(page.get_images() or page.get_drawings() or raw.strip())
                        item["status"] = "blank"
                        alerts.append("blank_with_graphics" if marked else "possibly_blank")
                        item["ocr_review"] = marked
                    elif visible < 80:
                        alerts.append("sparse")
                        item["ocr_review"] = bool(page.get_images())
                    if "\ufffd" in raw:
                        alerts.append("replacement_character")
                        item["ocr_review"] = raw.count("\ufffd") / max(visible, 1) > .01
                except Exception as exc:
                    item.update(status="failed", ocr_review=True)
                    item["warnings"].append("page_error:" + type(exc).__name__)
                item["sha256"] = digest(item["text"])
                pages.append(item)
    except Exception as exc:
        warnings.append("open_error:" + type(exc).__name__)
    return pages, warnings


def margins(pages):
    repeated = Counter()
    captions = Counter()
    reporter = re.compile(r"^\[\d{4}\]\s+\d+\s+S\.C\.R\.$")
    for page in pages:
        rows = lines(page["text"])
        page["header_lines"] = 0
        page["printed_folio"] = None
        if len(rows) >= 4:
            a, b = map(clean, rows[:2])
            if a.isdecimal() and reporter.match(b) or b.isdecimal() and reporter.match(a):
                page["printed_folio"] = a if a.isdecimal() else b
                for count in (1, 2):
                    captions[tuple(map(clean, rows[2:2+count]))] += 1
        found = set()
        for n, edge in page["edges"].items():
            value = clean(rows[n-1])
            match = FOLIO.fullmatch(value)
            folio = match and tuple(map(int, match.groups())) == (page["page"], len(pages))
            found.add((edge, "folio" if folio else "literal", "" if folio else value))
        repeated.update(found)
    for page in pages:
        rows = lines(page["text"])
        if page["printed_folio"]:
            for count in (2, 1):
                caption = tuple(map(clean, rows[2:2+count]))
                if (captions[caption] >= 3 and all(caption)
                        and (" v." in " ".join(caption) or
                             caption in (("Supreme Court Reports",), ("Digital Supreme Court Reports",)))):
                    page["header_lines"] = 2 + count
                    page["warnings"].append("retained_repeated_reporter")
                    break
        for n, edge in page["edges"].items():
            value = clean(rows[n-1])
            match = FOLIO.fullmatch(value)
            if (match and tuple(map(int, match.groups())) == (page["page"], len(pages))
                    and repeated[edge, "folio", ""] >= max(3, len(pages)*.75)):
                page["removed"].append(n)
            elif value and repeated[edge, "literal", value] >= 3:
                page["warnings"].append("retained_repeated_" + edge)


def boundary(value):
    marker = NUMBER.match(value)
    if marker:
        return "numbered", marker[1]
    sub = SUB.match(value)
    if sub:
        return "subparagraph", sub[1]
    compact = re.sub(r"\s+", "", value).upper()
    if compact in ("ORDER", "JUDGMENT", "JUDGEMENT", "DIRECTIONS", "FINALORDER"):
        return "order_heading" if compact in ("ORDER", "DIRECTIONS", "FINALORDER") else "heading", None
    if len(value) < 100 and re.search(r"\b(?:dissenting|concurring|separate) (?:judgment|opinion)\b|^\(?(concurring|dissenting)\)?$|,\s*J\.\s*\((concurring|dissenting)\)", value, re.I):
        return "opinion_heading", None
    if value.startswith(("“", "‘", '"', "«")):
        return "quotation_start", None
    if len(value) <= 80 and (value.isupper() or value.endswith(":")):
        return "possible_heading", None
    return None, None


def paragraph_text(values):
    merged = ""
    for value in values:
        join = (merged and merged[-1].isalpha() and value[0].islower()
                and "\t" not in value and "   " not in value
                and "   " not in merged.rsplit("\n", 1)[-1])
        merged += (" " if join else "\n" if merged else "") + value
    return merged


def structure(doc, pages):
    margins(pages)
    groups = []
    expected = []
    controls = 0
    internal = 0
    for page in pages:
        number = page["page"]
        starts = set(page.pop("blocks"))
        page.pop("edges")
        controls += len(CONTROLS.findall(page["text"]))
        first, gap = True, False
        for n, raw in enumerate(lines(page["text"]), 1):
            if CONTROLS.search(raw.rstrip("\x07\x08")):
                internal += 1
            value = clean(raw)
            if not value or n in page["removed"]:
                gap = not first
                continue
            expected.append((number, n))
            method, original = boundary(value)
            if n <= page["header_lines"]:
                method, original = "running_header", None
            if n == page["header_lines"] + 1 and page["header_lines"]:
                gap = True
            previous = groups[-1] if groups else None
            cross = (first and not method and previous and previous["refs"][-1][0] == number-1
                     and previous["values"][-1][-1].isalpha() and value[0].islower()
                     and not previous["method"].endswith("heading"))
            if not cross and (first or method or n in starts or gap or
                              (previous and previous["method"].endswith("heading"))):
                groups.append(dict(method=method or ("page_start" if first else "block"),
                                   original_number=original, refs=[], values=[], warnings=[]))
            group = groups[-1]
            if cross:
                group["warnings"].append("possible_page_join")
            refs = group["refs"]
            if refs and refs[-1][0] == number and refs[-1][2] == n-1:
                refs[-1][2] = n
            else:
                refs.append([number, n, n])
            group["values"].append(value)
            first, gap = False, False

    occurrences, mapped = Counter(), []
    raw_lines = [lines(p["text"]) for p in pages]
    for g in groups:
        values = g.pop("values")
        check = []
        for pg, start, end in g["refs"]:
            for ln in range(start, end+1):
                mapped.append((pg, ln))
                check.append(clean(raw_lines[pg-1][ln-1]))
        if check != values:
            raise ValueError("invalid line mapping")
        text = paragraph_text(values)
        key = " ".join(text.split())
        occurrences[key] += 1
        certain = g["method"] in ("numbered", "subparagraph", "order_heading", "heading") and not g["warnings"]
        if not certain:
            g["warnings"].append("uncertain_boundary")
        g.update(document_id=doc, paragraph_id=paragraph_id(doc, text, occurrences[key]),
                 cleaned_text=text, confidence="explicit_marker" if certain else "uncertain",
                 mapping="verified_line_range", page_start=g["refs"][0][0], page_end=g["refs"][-1][0])
    if mapped != expected or len({g["paragraph_id"] for g in groups}) != len(groups):
        raise ValueError("source coverage or identity mismatch")
    # Preserve reading order across retained running matter. Link probable
    # continuations without moving or deleting the intervening header.
    previous = None
    for g in groups:
        if g["method"] == "running_header":
            continue
        if (previous and previous["page_end"] + 1 == g["page_start"]
                and pages[g["page_start"]-1]["header_lines"]
                and g["method"] == "block" and g["cleaned_text"][0].islower()
                and previous["cleaned_text"][-1].isalpha()
                and not previous["method"].endswith("heading")):
            g["continuation_of"] = previous["paragraph_id"]
            g["warnings"].append("possible_page_join")
        previous = g
    return groups, dict(mapped_lines=len(mapped), eligible_lines=len(expected), controls_removed=controls,
                        unusual_control_lines=internal,
                        folios_removed=sum(len(p["removed"]) for p in pages))
