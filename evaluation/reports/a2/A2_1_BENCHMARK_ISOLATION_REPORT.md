# Benchmark isolation

Reuse evaluation/reports/PHASE1_BASELINE_REPORT.md and A1_3_DATA_LEAKAGE_RISK_REPORT.md. A1 has draft evidence and zero independent approvals. Keep scores provisional.

## Frozen identifiers

D07 retrieval has 30 intents and 90 language instances. R10 points to local 151 and R12 to 154, both statutory. Preserve the original ID mapping. The following distinct nonblank review/JUDGMENT_RELEVANCE_LABELS.csv candidate keys map to raw local IDs by provider identity. Missing keys may represent legitimate external targets. Blank annotations require separate review.

|Key|Local IDs|
|---|---|
|ik:1100200|84|
|ik:121499464|63|
|ik:125596|102|
|ik:13024806|55|
|ik:1412643|107|
|ik:1766147|37|
|ik:1859206|110|
|ik:223504|98|
|ik:38193145|111|
|ik:539407|103|
|ik:65277283|148|
|ik:66094441|112|
|ik:67470969|143|
|ik:75783520|116|
|ik:7582180|106|
|ik:78724635|20|
|ik:80997184|104|
|open:open_supreme_d01a041e8fd9052ee1de6ef700fd708228befd0b10aa4038857ad38db2838ff8.pdf|163|

Within evaluation/benchmarks use D03_ner100.csv (file, row0, id), D04_summ10.csv (split, row0, id), D05_lmt30.csv (aligned hi_id and ta_id plus offsets) and D07 CSV IDs as frozen selectors. Preserve exact values in place with BENCHMARK_MANIFEST.json and evaluation/datasets/DATASET_CHECKSUMS.csv. Scope D01 precedent and statute IDs separately and D02 IDs by task, split and fold. D04 and D05 reuse D02. D06 opaque filenames cannot establish independence.

## Controls for later work

1. Allowlist acquisition roots. Keep evaluation queries, review JSON, rubrics, translations, expected citations, relevance grades, raw outputs, metrics, snapshots, backend heldout/results and backups outside ingestion, prompts, training, threshold selection and caches. Restrict scorers to a separate read-only evaluation view. Development examples need overlap checks too.
2. Preserve legitimate candidate texts including known targets. Maintain a separate candidate ID crosswalk. Check provider IDs, normalized text hashes and near duplicates across sources. Group parallel languages, aliases and related case versions before splitting. Quarantine ambiguous training overlaps for review. Never use relevance to choose imports.
3. Compare Module2 conversions and training splits against D03 and IL-TUR before claiming unseen NER results. Historical examples or shared translations may recur. Freeze B1 corpus manifest and scoring inputs before B2. Compare identical candidates and keep a new untouched test set for future tuning cycles. No overlap clearance or access changes performed.
