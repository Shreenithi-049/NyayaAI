"""Single-request, local PDF review. No repository, model provider or persistent job."""
import re
from collections import Counter

import fitz
from fastapi import HTTPException

from app.models.legal_document import DocumentCategory
from app.services.multilingual_pdf_processor import clean_digital_text, multilingual_pdf_processor as processor
from app.services.query_intelligence import words, references

MAX_BYTES = 50 * 1024 * 1024
DATE = re.compile(r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9},?\s+\d{4})\b")
ACTION = re.compile(r"\b(?:shall|must|directed|ordered|required|within|hearing|deadline)\b|வேண்டும்|உத்தரவு|விசாரணை|आदेश|सुनवाई|अनिवार्य|के भीतर", re.I)


def analyze_upload(file, title, category, enable_ocr=True, focus=None):
    try:
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Only PDF files are allowed")
        try:
            kind = DocumentCategory(category.upper())
        except ValueError:
            raise HTTPException(400, "Invalid category") from None
        raw = file.file.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "PDF exceeds 50 MiB")
        if b"%PDF-" not in raw[:1024]:
            raise HTTPException(400, "Invalid PDF")
        passages, missing, pages, ocr_pages = [], [], [], []
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            if pdf.needs_pass or not pdf.is_pdf:
                raise HTTPException(422, "An unlocked PDF is required")
            for page in pdf:
                text = clean_digital_text(page.get_text())
                if len(text.strip())<30 and enable_ocr and processor._tesseract_available:
                    extracted = processor._ocr_page(page, page.number + 1, pdf, text, 200)
                    text = extracted.text
                    if extracted.ocr_text:
                        ocr_pages.append(page.number+1)
                if not text.strip():
                    missing.append(page.number + 1)
                else:
                    pages.append(f"--- Page {page.number+1} ---\n{text.strip()}")
                for line in re.split(r"(?<=[.!?।])\s+|\n\s*\n", text):
                    line = " ".join(line.split())
                    if line:
                        passages.append((page.number + 1, line))
        if not passages:
            raise HTTPException(422, "No readable text. Supply a searchable PDF or enable OCR.")
        counts = Counter(term for _, line in passages for term in words(line))
        focus_terms = words(focus)

        def weight(pair):
            line = pair[1]
            tokens = words(line)
            return (len(tokens & focus_terms), bool(ACTION.search(line)),  sum(counts[t] for t in tokens) / max(1, len(tokens)) ** .5)

        ranked = sorted(passages, key=weight, reverse=True)
        selected = sorted(ranked[:3], key=lambda pair: pair[0])
        summary = "\n".join(f"[{page}] {line[:400]}{'…' if len(line)>400 else ''}" for page, line in selected)
        checks = []
        for key, find in (("action", ACTION.search), ("dates", DATE.search), ("references", references)):
            for page, line in ranked:
                match = find(line)
                if match:
                    offset = max(0, match.start() - 80) if hasattr(match, "start") else 0
                    checks.append({"kind": key, "page": page, "excerpt": line[offset:offset+280]})
                    break
        if not checks:
            checks.append({"kind": "review", "page": selected[0][0], "excerpt": selected[0][1][:280]})
        review_text = "\n\n".join(pages)
        return {"review_text":review_text if len(review_text)<=750000 else None,
                "review_too_large":len(review_text)>750000,"ocr_pages":ocr_pages,
                "uploaded_document": {"id": None, "title": title, "category": kind.value,
                                     "summary": summary}, "similar_cases": [], "stored": False,
                "recommendations": checks, "unreadable_pages": missing}
    except HTTPException:
        raise
    except (RuntimeError, ValueError, OSError, fitz.mupdf.FzErrorBase):
        raise HTTPException(422, "Unable to read this PDF") from None
    finally:
        file.file.close()
