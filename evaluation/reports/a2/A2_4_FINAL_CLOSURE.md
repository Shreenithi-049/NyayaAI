# A2.4 final acquisition closure • 31 December 2026

**PASS for pilot acquisition, integrity and provisional screening.** Ready for an isolated A2.5 handoff. No A2.5 work started. A2.7 legal validation remains at 0 of 100. [Screening breakdown and A2.7/A2.8 priorities](A2_4_PILOT_SCREENING.md).

## Reconciliation

* Original 51 candidates plus 149 new candidates give 200 revised entries across 2,713 metadata rows. Six duplicate flags and zero malformed skips. All 200 entries matched local S01 source rows. The acquisition ledger accounts for 140 successful records and one terminal failure. The other 59 were never attempted (nine from 2023, five from 2024 and 45 from 2025). No pending transfers, partial files or orphan PDFs.
* **141 of 200 attempts**, zero retries. The event log contains two FETCHING entries per successful attempt for start and reservation, followed by STAGED and ACQUIRED. The one FETCHING → FAILED sequence is rank 69, year=2025/2025_6_395_401, PermissionError. It has no file or screening entry and is excluded from handoff. The failure stage cannot be determined conclusively from the retained log.
* **31,641,855 bytes retained (30.18 MiB)**. The ledger charged **31,780,342 bytes (30.31 MiB)** including 138,487 bytes reserved against the failed attempt. Exact failed-transfer bytes are unknown. Preserve the full charge for budgeting. Remaining allowance is 230,363,658 bytes (219.69 MiB) against 250 MiB. Every PDF was within 20 MiB. Free space was approximately 9.58 GiB at audit start, above the 8 GiB floor.
* All 140 PDF sizes and SHA256 values matched. All 3,874 pages yielded text. Zero exact file, normalized-text, case-folded punctuation-normalized text or source identity duplicates. Case ID and CNR plus decision date also showed no collisions. Near duplicates and legal identity still need review. Source URLs, stems, year partitions, projected metadata and local checksums were reconciled offline. Authority authenticity was not re-established online.
* The 51 original ledger rows reconstructed the historical 43,024-byte JSON with SHA256 16797167bca8ca70870969324e917f034efd6934cef583184f5994b3d9276ea6. Original source and candidate manifest hashes matched the earlier pilot. All original PDF hashes and provenance remain intact.

## A2.5 input contract

Use the local [pilot handoff](../../corpus/data/manifests/pilot_handoff.json) as the 140-document allowlist. SHA256 af5089a162a6294f35daa5fe95a1e8f5f443cabdac0fca6b92a5cd078be62948. It includes repository-relative PDF paths, source IDs, checksums, screening pointers, outcomes and unreviewed status. Keep all three outcome groups separate. Do not infer acceptance from file inclusion.

Paths below are relative to evaluation/corpus/. The handoff pins the 11 input files by SHA256, in addition to individual PDF hashes.

|Use|Inputs|
|---|---|
|Source files|data/raw/{document_id}.pdf and data/metadata/parquet/year=YYYY/metadata.parquet for 2023, 2024 and 2025|
|Revised metadata and candidates|data/manifests/next/sources.json and data/manifests/next/candidates.json|
|Original lineage|data/manifests/sources.json and data/manifests/candidates.json|
|Acquisition evidence|data/manifests/acquisitions.json and data/logs/acquisition/events.jsonl|
|Provisional evidence|data/processed/screening.json and policy.json|

Use judgment.schema.json and manifests.schema.json as design references. The handoff is a separate audit snapshot. Raw data and handoff remain Git-ignored.

## Preservation and regression checks

All 35 existing offline tests passed in 7.596 seconds. Command from the repository root

    .\backend_fastapi\venv\Scripts\python.exe -B -m unittest discover -s evaluation/corpus -p test_pilot.py

Compared 251 files in backend_fastapi/app, backend_fastapi/scripts, frontend/src and frontend/public with the Phase I source backup, excluding bytecode. No differences. The production database matched its Phase I backup and recorded hash ee75a33c8763834b33350b659ee4029e073dc1eb0d9629ce9f6f8b1fe5cdb74b with an empty WAL. The separate evaluation snapshot matched its own [recorded hash](../../metrics/PHASE1_BASELINE_CONFIGURATION.json).

All 55 B0 checksum entries matched. Two complete file-content inventories agreed for B0 (56 files) and the original Phase I backup (2,661 files). This verifies stability during closure. No historical whole-tree hash was available for the original backup. No live downloads, training, embeddings, indexing, application changes or dataset commits.
