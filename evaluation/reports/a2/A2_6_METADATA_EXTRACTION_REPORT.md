# A2.6 • Case metadata

All 140 records retain original source fields, text extractions with evidence and reconciled values separately. Of 2,380 field slots, 1,780 have normalized values (74.79%). There are 1,116 text extractions including disputed values. Source-only fields do not constitute text verification.

| Field | Normalized documents | Text candidates | Conflicts |
|---|---:|---:|---:|
| Court, CNR, language (each) |140|0|0|
| Neutral and reported citations, bench (each) |140|140|0|
| Case number and type (each) |139|139|0|
| Petitioner and respondent (each) |139|0|0|
| Title |138|138|2|
| Judges |124|140|16|
| Decision date |122|140|18|
| Appellant, defendant, reportability, subtype (each) |0|0|0|

The 36 disagreements affect 34 documents. Check the individual fields before use. Source judge lists were proper subsets of printed benches in 95 records. Retain both versions. For 2025_6_303_306, the source gives 5 May and the caption 6 May 2025. The date remains open. Missing fields do not establish absence.

Rules look for the current adversarial title between the reporter and docket, then the caption date immediately before the bench. Body dates and cited titles cannot substitute. Limited opening windows miss nonstandard captions. Party order alone supplies no procedural role. English is a source path indication. Unicode normalization, whitespace folding, case-insensitive comparison, compact identifier keys and ISO dates leave original surfaces intact. Similar names do not establish identity.

See [document metrics](A2_6_DOCUMENT_ENRICHMENT_METRICS.csv) and [review procedure](A2_6_TEST_REPORT.md).
