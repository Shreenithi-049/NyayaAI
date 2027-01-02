# A2.1 ? Existing corpus and storage audit

31 December 2026. Read-only local inspection. B0 remains frozen. A2.2 has not started.

## Reconciliation

|View|Count|Interpretation|
|---|---:|---|
|Database|190|161 JUDGMENT, 15 LANDMARK_CASE, 14 ACT|
|Provider rows|189|157 Indian Kanoon including legacy URLs, 28 Dattam High Court and four Dattam Supreme Court. Mock 1 excluded.|
|Source representatives|183|A0 reconstructed searchable set, 40 without primary body. Includes two parliamentary debates.|
|Judicial candidates|131|117 JUDGMENT and 14 LANDMARK_CASE after title and debate exclusions. 99 from IK and 32 from Dattam.|
|Distinct populated judicial texts|99|100 bodies with one exact duplicate pair. 31 further candidates lack bodies. Unique validated decisions unknown.|
|Statutory material|56 rows, 50 keys|14 ACT plus 42 JUDGMENT rows. Includes provisions and a Constitution title. Complete enactment count unknown.|

Operational files total 77,454,465 bytes (73.87 MiB) including shared database overhead and cached PDFs. Extracted text, chunks and embeddings are already inside SQLite. No active FAISS located. Inventory rows overlap by design. Exclude seeds, derived data, tests, archives, snapshots and backups from production counts. Licence terms are recorded from local manifests only. Unknown rights require confirmation before reuse.

## Decision

Core lexical and dense retrieval can use local data. The public court importer offers a route independent of Indian Kanoon. Prioritize original retention and validated metadata. Screened commercial coverage is thin, especially arbitration and commercial procedure. Under measured averages 1,000 additions fit with staged monitoring. Plan extra storage before 5,000. Validation yield, peak memory and latency remain unmeasured. Keep B1 algorithms fixed and B2 on the same expanded corpus.

## Evidence and navigation

Reused docs/audit/A0/04_DATASET_FAISS_AUDIT.md, evaluation/reports/PHASE1_BASELINE_REPORT.md, A1_3_DATASET_AVAILABILITY_AUDIT.md and evaluation/datasets/DATASET_MANIFEST.csv. Rechecked SQLite counts, source keys, fields, file metadata and bounded text in place. No new A1 experiment, OCR, inference, index creation, download or external licence verification.

* [Inventory](A2_1_DATASET_INVENTORY.csv) and [schema](A2_1_DATABASE_SCHEMA_AUDIT.md)
* [Quality](A2_1_CORPUS_QUALITY_REPORT.md) and [domain screen](A2_1_DOMAIN_COVERAGE.csv)
* [Components](A2_1_INGESTION_COMPONENTS.md), [storage](A2_1_STORAGE_FEASIBILITY.md) and [isolation](A2_1_BENCHMARK_ISOLATION_REPORT.md)
