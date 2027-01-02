# Recommended source strategy ? A2.2

## Stage decisions

Targets below mean additional distinct, validated judgments. Neither the baseline's 99 strings nor downloaded candidates automatically qualify. Use [A2.1 assumptions](A2_1_STORAGE_FEASIBILITY.md) with an 8 GiB floor on the working volume. At an A2.2 reading of 9.61 GiB free the growth budget was approximately 1.61 GiB.

|Target|A2.1 estimated peak GiB|Approximate free after peak GiB|Recommendation|
|---|---:|---:|---|
|100|0.144|9.47|S01 across several years. Validate in groups of ten.|
|1,000|0.786|8.82|Conditional. Recalculate after the pilot, grow in batches of up to 100.|
|5,000|3.641|5.97|Defer until storage is expanded or use a separately budgeted volume. Preserve originals and backups.|

These peaks include the A2.1 allowance for temporary work and a copy. They exclude full annual archives. The sampled SC HEAD advertised 182,719 bytes against a 55,325-byte historical mean. One object cannot establish a new mean. A 1 MiB average could exhaust the 1,000-case margin. Before each batch compare live free bytes minus all planned outstanding writes, working space, archives and backups with 8 GiB. Stop before crossing it. Reject or defer unknown or excessive lengths unless a safe streamed ceiling is reserved. Avoid retaining duplicate representations. Do not delete baselines to create space.

## Selection and review

1. Read public S01 yearly metadata first. Retain source key, capture date, URLs, court, case ID, CNR, decision date, language, citations, licence, restrictions and metadata version. Separate missing fields from inferred values.
2. Prioritize contract breach, arbitration and awards, recovery and unpaid debt, commercial procedure, damages, injunctions, insolvency and corporate disputes, and intellectual property. Use terms and party names for triage only. Include a sample of low-signal records to detect misses. Aim for ten distinct primary examples per domain in the first 100 and allocate the remaining twenty to observed gaps. Allow multiple labels, count each decision once, and report shortfalls instead of forcing assignments.
3. After separate approval, map English stems, check HEAD, stream individual permitted PDFs with caps, then record hashes, byte length and retrieval time. Validate PDF readability, page order, parties, court, date, reasoning and disposition. Flag short orders, scans and truncation for human review. Quarantine restricted or ambiguous records. Retain provenance for corrections and withdrawals.
4. Compare source IDs, citation, date, normalized text and related-case identifiers across providers. Review collisions, translations and connected orders manually. Require reviewer, relevance rationale, completion check and rights status before counting. Record rejected counts and usable yield. Preserve B0. Separate benchmark labels and held-out material per the benchmark plan.
5. Expand to Madras, Delhi, Bombay, Karnataka and Calcutta only when metadata indicates an actual gap and exclusions have been checked. Start with the smallest suitable public partition. A partial date or geographic sample cannot represent a court. Keep direct eCourts access for manual verification. Use India Code and Gazette evidence for dated statutory validation.

## Minimal dependencies for future stages

A2.3 metadata selection needs Python standard library HTTPS, CSV, JSON, XML and the existing PyArrow Parquet reader. A2.4 bounded individual acquisition adds installed PyMuPDF (fitz) for digital PDF validation, plus standard hashlib and pathlib. The existing httpx client can be reused. No new packages, AWS SDK, database migration, FAISS, OCR or embedding model required for these steps. The backend virtual environment resolved pyarrow and fitz and both were used for metadata or research paper inspection. Existing open_courts.py and import_open_courts.py are references only. Keep database publication and indexing outside these verification stages.
