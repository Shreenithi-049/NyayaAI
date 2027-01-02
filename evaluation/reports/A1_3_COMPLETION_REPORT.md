# A1.3 completion decision · 29 December 2026

**Partially complete.** Selection, local availability assessment, provenance and licence documentation, and benchmark candidate preparation are complete. D06 rights, outstanding access evidence, language review and authoritative answer verification remain open. No final Phase I experiment, paid API call, model training, data acquisition, collector execution or production import was performed.

|Dataset ID|Dataset name|Local availability|Files verified|Licence status|Evaluation readiness|Remaining action|
|---|---|---|---|---|---|---|
|D01|IL-PCSR|Available but incomplete|4 Parquets decoded, 627 dev and 627 test queries|Gated CC BY-NC-SA, no redistribution|Dev/test compatible, not yet evaluated|Confirm gate. Training file absent, optional for baseline.|
|D02|IL-TUR|Available and verified for selected tasks|24 decoded Parquets, six tasks|Gated CC BY-NC-SA|Task adapters and protocol checks pending|Confirm access, folds, label maps and scope.|
|D03|InLegalNER|Available and verified|3 ZIPs and 6 JSON, 4,501 test|MIT card, gated, prior access documented|100 recovered, historical replication only|Confirm current rights and reserve fresh validation.|
|D04|In-Abs|Available and verified|2 shared SUMM files, 7,030/100|IL-TUR terms apply|10 selected, not yet evaluated|Freeze rubric and isolate references.|
|D05|MILPaC|Available and verified|3 shared L-MT files, 6,516 pairs|Gated benchmark and non-commercial upstream|30 sources selected, not yet evaluated|Fluent review, no statute subset claim.|
|D06|Indian Legal Document Similarity|Available but licence clarification required|445 opaque file hashes only. Both ZIP sizes match listing.|No explicit grant identified|Access pending for use|Obtain terms, validate archives, annotations and cross-split duplicate.|
|D07|Commercial legal benchmark|Available but incomplete|3 new input CSVs|Internal candidates|Not yet evaluated|Native-language checks and A1.5 adjudication.|

Verified means the documented local structural checks passed. It does not certify rights, amendment currency, legal correctness or experimental performance.

## Evidence

- [Selection](A1_3_EVALUATION_DATASET_SELECTION.md), [availability](A1_3_DATASET_AVAILABILITY_AUDIT.md), [licences](A1_3_DATASET_LICENCE_AND_ACCESS_REPORT.md), [compatibility](A1_3_DATASET_COMPATIBILITY_REPORT.md), [leakage](A1_3_DATA_LEAKAGE_RISK_REPORT.md) and [source coverage table](A1_3_AUTHORITATIVE_SOURCE_VERIFICATION_REPORT.md).
- [CSV registry](../datasets/DATASET_MANIFEST.csv), [JSON registry](../datasets/DATASET_MANIFEST.json), [491 checksums](../datasets/DATASET_CHECKSUMS.csv), [missing files](../datasets/MISSING_DATASETS_AND_FILES.md). Recalculation matched all 488 original files and three D07 drafts. No new raw copies.
- [Benchmarks](../benchmarks/README.md) contain 30 intent triplets, 15 unverified citation propositions, 10 assistant triplets, 100 NER pointers, 10 distinct summary IDs and 30 distinct aligned English passages with both targets. Empty review templates cover citations, assistant, translation, response time and dependencies. No answer or result columns populated.
- Nine external reference PDFs passed file checks, zero certified as legally current. Three initial holds and four missing commercial statutes. No verified judgment set. Prioritize the commercial gaps, related IP, employment and banking authorities, dated provisions and controlling cases before labeling. See the source table for the five requested repositories and two court catalogues.

## Protection checks

The prior root ignore rules were insufficient for Parquet, annotations and baseline snapshots. Added evaluation/.gitignore for raw datasets, snapshots, raw outputs and private review directories with explicit public metadata exceptions. git check-ignore --stdin covered 488/488 original files. No tracked files found in evaluation/datasets, evaluation/snapshots or backend_fastapi/module2_local. No commit, push, removal or history rewrite. Recheck permitted metadata before publishing. Local download permission does not authorize dataset publication.

Git showed no tracked backend or frontend diff. Observed sizes and modification timestamps remained equal across checks for backend_fastapi/nyayaai.db (71,258,112 bytes), evaluation/snapshots/phase1_baseline.db (71,258,112), its SHM/WAL sidecars and deployed NER and roles safetensors (90,317,988 and 90,884,900). No database connection or model loading in this stage. This is scoped evidence, not a full binary comparison of all protected assets. Research documents were read only. Last verification showed 4,832,612,352 bytes free, above the 4 GiB reserve.

## Handoff

1. Confirm gated-use records, keep D06 quarantined, and resolve benchmark leakage checks.
2. Freeze multilingual wording and independent review protocol. Keep any revision versioned. Do not tune against sampled records.
3. Resolve the seven missing or held statutes, verify existing editions and collect relevant judgments in a separately authorized stage. Require two reviewers and adjudication before scoring. A1.5 evidence work can begin. Final baseline scoring is blocked.
