# A2.7.1 • Independent annotation guide

Use the original PDF as authority for what was printed. Record physical PDF page and exact quoted evidence. The UTF-8 pages are A2.5 transcriptions. Page numbering starts at 1. Offsets count Unicode code points from 0 within the unmodified page including newlines, end excluded. Never guess offsets from a PDF viewer. Flag discrepancies. Do not annotate an inferred paragraph number.

## Blind inventories

Read the entire indicated page file from 0 up to its stated exclusive end. Annotate every fully contained substantive occurrence, including quotations, headnotes and repeats. Exclude folios and confirmed running furniture. Flag interrupted or illegible spans for adjudication. Include nested mentions with distinct types and independently meaningful boundaries. Use one row per unique page/span/type. Use the most specific explicit person role instead of duplicating a generic person label for the same referent. Exclude surrounding punctuation and whitespace unless internal to the legal form.

Use these 16 codes

- court, tribunal, government_body, organisation, location for the complete named institution or place.
- judge, advocate, party, person for contextual names or caption sides. Include meaningful party suffixes. Avoid inferring office from ordering.
- case_identifier for the full docket, date for the complete date, money for currency and amount with scale.
- statute for the named instrument including year if printed, provision for the marker and number including subdivisions or a coordinated list. Annotate the instrument separately. Enter the normalized instrument in target only when context connects it. Retain historical law and distinguish ambiguous abbreviations.
- citation for a complete formal reporter or neutral reference, precedent for the cited adversarial name. Keep parallel citations separate. Use attribution current, cited, cited_name or quoted_name as appropriate. For a verifiable external formal local match record its document ID in target. Mark no applicable link NA and unresolved links ?. Never infer legal treatment.

Normalize text with Unicode NFC, case folding and collapsed spaces. Use ISO dates where explicit. For dockets and formal citations keep only letters and digits in order, lower case. For titles normalize the adversarial separator to v. Preserve aliases, reporter years and legal instrument names. Evidence retains original spelling.

## Document and targeted checks

- Metadata — read the caption, decision line and bench. Distinguish the decision from filing dates, cited cases and hearing dates. Record full printed judge names in order, comma-separated, omitting judicial suffixes. Identify author only with explicit evidence.
- Domains — use labels.csv. Read issues, legal reasoning and disposition. Enter the central code first, then all material secondary codes separated by | without spaces. Exclude incidental mentions. Use unknown alone for insufficient evidence and other for a clear uncovered issue. General legal relevance is independent of commercial screening.
- Relationships — record source, relation and target with the passage supporting attribution. Consider court, author, parties, representation, citation, statute, provision and domain. Separate quoted speakers. A citation does not establish endorsement.
- Identity — compare both captions, numbers, dates, courts, operative orders and language. Distinguish same judgment, translation, different order, related proceeding and unresolved. Preserve both files.
- Technical — visually compare flagged pages and source text. Identify any loss and whether human transcription or OCR review is needed. Do not perform OCR.

## Synthetic examples only

In the invented string “Section 8 of the Example Act”, Section 8 occupies [0,9) and Example Act occupies [17,28). Record both and link only where the text supports it. In invented “A v. B (2099) 7 XYZ 12”, a case name and a reporter are distinct mentions. A quoted submission mentioning that case establishes no holding.

## Comparison after freeze

Correct means supported and matching the declared criterion. Incorrect means a wrong or spurious prediction. Missing means an independently recorded item with no corresponding prediction. Uncertain means unresolved evidence or disagreement. NA means outside the defined check. Blank means unreviewed. Preserve independent entries through adjudication. Exact spans require equal boundaries and type. Relaxed matches allow overlap with equal normalized value and type. Score repeated mentions one-to-one. See [protocol](A2_7_EVALUATION_PROTOCOL.md).

## V4 module evidence

Use the modules column as a checklist for existing tasks. Document relevant observations in evidence. Record only visible facts and use uncertainty for ambiguity.

|Area|Review scope|
|---|---|
|M1 NyayaLingua|Preserve original Unicode, language, legal terminology and exact name boundaries. Record transcription loss separately.|
|M2 NyayaFlow|Record dated procedural events and instrument identities. Separate filing, hearing and decision dates.|
|M3 NyayaRipple|Check statute and provision identity at the stated date. Keep historical and current enactments distinct. Distinguish citation from reliance.|
|M4 NyayaCompute|Transcribe amount, scale, currency, payment event and associated date if explicit. Distinguish an allegation from a payment ordered or made.|
|M5 NyayaTrace|Record stable ID, physical page, half-open span and explicit paragraph number if printed. Verify each speaker and relation endpoint.|

The 16 blind span types remain fixed. Event and payment context belongs in evidence. No extra event or financial benchmark is implied. English pilot observations cannot validate Tamil or Hindi performance.
