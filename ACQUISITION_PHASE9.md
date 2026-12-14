# NyayaAI acquisition and search validation

14 December 2026 · Phase 9 · Offline

## Findings

The active SQLite database contains 158 rows. Six are aliases and one is a nonnumeric test fixture. There are 151 distinct eligible Indian Kanoon IDs, all with validated 1,024-dimensional BGE-M3 indexes and 1,349 active chunks. There are no pending or failed canonical records. For 31 records neither judgment_text nor extracted_text is available. Their indexes use available descriptive fields. Search coverage does not imply full text availability.

All local IDs 1 through 86 are present, including fixture ID 1. SQLite quick_check returned ok and foreign_key_check found no violations. The available backup lacks a legal_documents table, so the historical contents of the originally reported 86 legal documents cannot be independently confirmed. The two private uploads removed in Phase 2 were IDs 108 and 109. Private case analysis remains separate from shared search.

Phase 9 acquired zero live documents and issued zero paid requests. The checkpoint was absent, so historical duplicate skips, total provider transfers and a successful live synchronization date are unknown. Six hidden aliases measure stored redundancy. The 151 eligible IDs measure local coverage. Neither measures the size of the provider corpus.

## Original limitation and provider evidence

The previous FastAPI startup called dataset_loader.load_all. It searched fixed seed phrases on page zero and considered only the first three results per query. Overlap, failed requests and records already saved explain variable small increments on startup. Startup now performs no acquisition.

[Phase 2](ACQUISITION_PHASE2.md) records eight earlier authorized single-page probes, including different pages of 1990 Supreme Court decisions. It documents date and court filters, document and metadata lookup, original copies, negative statute searches, provider pricing assumptions and uncertainties. No new live probe was made during this validation. An account-specific rate limit, reliable update feed, unrestricted bulk grant and exhaustive enumeration remain unverified.

## Functional checks

| Area | Evidence and limits |
|---|---|
| Historical and bulk acquisition | A dated fixture traversed 13 pages and handled all 125 simulated IDs. Tests cover date splitting, invalid ranges, drifting totals, unavailable text and unresolved windows. Searches split above the 1,000-page ceiling where dates allow. Single-day saturation still needs narrower scopes. |
| Duplicates and revisions | Repeated hits produced one recorded skip in the restart fixture. Concurrent writes, unchanged bodies, metadata-only updates, genuine revisions and rollback are tested. The live cumulative skip count cannot be reconstructed. |
| Scheduling | The independent worker polls every five minutes from 02:00 IST, overlaps recent dates and rotates ten older IDs per pass. Offline tests covered missed days, new and existing hits, crash recovery, a partial result, provider throttling and budget rollover. No scheduled service was installed or enabled. |
| Reliability | The shared lock prevents overlapping workers. The client uses two-second default spacing and at most three attempts for transient failures. Daily retries honor longer Retry-After delays and persist estimated costs. Checkpoints survive interrupted runs. Live failure recovery and actual account charges remain untested. |
| Rotation correction | The original selection skipped 120 records marked with the provider account. Using the canonical source rule now includes them and rejects user-owned records even with provider-style IDs. Sixteen read-only batches reached all 151 distinct IDs. This supersedes the narrower Phase 5 selection. |
| Indexing | Changed chunks use batches of up to four, retry individually and publish transactionally. A forced embedding failure in a disposable test left the prior index intact. The audit verified each canonical document and the SQL search eligibility count. No relevance guarantee follows for arbitrary queries. |
| Retrieval and roles | English, Tamil and Hindi Section 19 queries each returned two results with source links. Phase 7 checked Citizen, Lawyer and Judge service paths offline. Frontend tests exercised rendered components. Browser login, live provider results, live translations and a real 24-hour background run were not tested. |
| Analytics | The dashboard and independent completeness check agreed on 151 eligible and indexed records. Court, year and category counts each summed to 151. |

## Performance observations

Run from backend_fastapi with the local models cached. Use OMP_NUM_THREADS=2 to reproduce the test setting.

```
python -X utf8 -m scripts.validate_repository
```

The validator opens the active repository read-only and builds disposable SQLite fixtures. The test machine reported eight logical CPUs, two PyTorch threads and no CUDA device. A sampled peak working set was about 1.79 GiB for the final benchmark process. The first embedding took 27.430 seconds including model load. The next took 0.369 seconds and reused the same model instance. The final full index audit took 10.336 seconds and the statistics query took 1.600 seconds. Local BGE-M3 search took 6.493 seconds in English, 6.472 in Tamil and 4.939 in Hindi for equivalent Section 19 queries.

| Synthetic single-chunk records | Initial search | Final search | Final statistics |
|---|---:|---:|---:|
| 150 | 0.479 s | 0.425 s | 0.115 s |
| 1,500 | 5.616 s | 2.699 s | 0.824 s |

The final ranking query avoids reloading vectors and unrelated analysis fields after scoring. The synthetic test reuses one query vector and repeats a short document with distinct IDs. Timings are single observations under varying machine load. They do not measure concurrent traffic, network latency or long judgment throughput. SQLite has document and language indexes and a unique document/chunk/model key. Exact scoring still parses and scans all eligible vectors. Larger collections need representative load tests before deployment. Measure long-document write contention and evaluate vector indexing against exact retrieval quality before changing storage.

## Files and reproduction

Principal files inspected include the following paths and the implementation files listed below. Paths are relative to backend_fastapi unless otherwise stated.

- app/core/database.py, app/core/config.py, app/models/legal_document.py, app/models/multilingual_index.py, app/services/multilingual_embedding_service.py, app/services/citizen_chat_service.py, app/services/background_processor.py and the original startup and seed loader from Git.
- tests/test_dataset_startup.py, tests/test_multilingual_search.py, tests/test_document_reader.py, tests/test_citizen_chat.py, scripts/test_multilingual_embeddings.py and scripts/test_multilingual_extraction.py.
- Frontend package.json, src/App.js, src/api/axios.js, src/components/RepositorySearch.jsx and the repository pages.

Phase 9 added scripts/validate_repository.py and this report. It changed app/repositories/document_repository.py, scripts/daily_sync.py, tests/test_repository_sources.py and app/services/multilingual_search_service.py. It removed the leading Unicode byte order mark in the two RepositoryStats component files and linked this report in README.md.

Earlier acquisition work created app/services/{acquisition,acquisition_repository,private_analysis,repository_stats}.py, scripts/{acquire_indian_kanoon,audit_provider_ids,daily_sync}.py, tests/test_{acquisition,daily_sync,private_analysis,provider_identity,repository_stats}.py, frontend/src/components/{PrivateReview,RepositoryStats,RepositoryStats.test}.jsx and the Phase 2 through Phase 8 reports.

The broader working tree includes edits to app/main.py, app/api/{documents,judge,judgment_comparison,multilingual_documents,research,translation}.py, app/services/{cached_translation_service,case_brief_service,dataset_loader,document_service,ik_ingestion_service,indian_kanoon_service,judgment_comparison_service,legal_research_service,multilingual_document_service,multilingual_indexing_service,query_intelligence,semantic_search_service}.py, scripts/backfill_multilingual_embeddings.py and tests/test_{phase4_pipeline,query_intelligence}.py. Frontend changes cover the three language files, useLocalizedOutput, researchService, the repository and upload pages, CitizenCaseAnalysisPage and DashboardOutput tests. These include pre-existing work.

### Offline checks

```powershell
# From backend_fastapi with the virtual environment active
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:OMP_NUM_THREADS = "2"
python -m unittest discover -s tests
python -X utf8 tests/test_multilingual_search.py
python -X utf8 tests/test_phase4_pipeline.py
python -X utf8 scripts/test_multilingual_embeddings.py
# From frontend
npm.cmd test -- --watchAll=false --runInBand
npm.cmd run build
```

The production build used a separate output folder with source maps disabled. The runtime reports missing optional OCR dependencies, so actual scanned PDF recognition remains unverified. No paid worker was started. See [daily operation](ACQUISITION_PHASE5.md) before enabling it with explicit spending authorization.

Final results were 78/78 backend unit tests, 23/23 multilingual retrieval checks, 6/6 pipeline groups, 22/22 embedding checks and 30/30 frontend tests across eight suites. The final production build compiled successfully. The injected indexing failure in the recovery test was expected.
