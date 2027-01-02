# A2.5 cleaning and traceability

[Implementation](../../corpus/structure.py) • [Structure counts](A2_5_PARAGRAPH_STRUCTURE_REPORT.md)

The preserved page text is the PyMuPDF digital text layer in original extraction order. One-based physical pages are authoritative. Each page has its own SHA256. The document original hash uses UTF-8 concatenation of those raw strings without inserted delimiters. The separate A2.4 normalized hash collapses whitespace per page and joins pages with a space. Both checks have different purposes. The clean hash uses newline-separated cleaned units in source order.

## Transformations

1. Standardize CRLF and CR to LF for line references, preserve raw strings, normalize working lines to NFC and remove C0/C1 controls other than structural whitespace. Insert a space where deleting an embedded control would concatenate adjacent tokens. Preserve Unicode letters, marks, monetary symbols and punctuation. Do not transliterate.
2. Trim outer whitespace, limit long space runs to four spaces and retain internal tabs. Join plausible wraps between alphabetic and lowercase characters with a space. Retain ambiguous newlines and hyphens. Tables and visual indentation are approximate in extracted text.
3. A standalone Page X of Y line can be omitted only in an aligned outer 9% block, matching physical page and total and repeated on at least three and at least 75% of pages at that edge. No such lines were removed in this pilot. Retain other repeated margins. Recognize reporter text only with an opening reporter pattern, numeric folio and recurring caption or court report title. 3,648 pages across 133 documents retained such headers. No judicial wording or footnotes were deliberately redacted.
4. Log processing version, warnings, page removals and document counts. The cleaner encountered 3,817 controls and flagged seven lines with unusual or embedded controls. The original text retains them. No spell correction, translation, OCR or generative rewrite.

## Verification

Every cleaned unit carries one or more refs triples of physical page, first line and last line inclusive. Lines are counted from one after line-ending normalization. No character coordinates are claimed. The independent post-run check rebuilt all 44,329 units from their referenced original text and compared them with stored cleaned strings. All 160,003 eligible nonempty working lines occurred once in source order. SHA256 verification covered every output, original page and PDF. The historical evidence check matched all 1,638 normalized excerpts and their terms on the recorded pages without reranking.

8,432,480 original characters became 8,298,539 cleaned characters, a net reduction of 133,941. The minimum document retention was 98.2063%. Zero documents crossed the 95% retention warning threshold. After the declared normalization and exclusions, the ordered non-whitespace sequence was conserved. These checks support traceability and transformation consistency. They cannot detect text already absent from the PDF text layer or establish substantive legal correctness.
