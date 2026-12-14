# Phase 3 — Resumable acquisition

The worker runs separately from the web server. This phase was tested offline with synthetic provider responses and disposable repositories. No paid API calls or production document imports were authorized for this phase.

## Safe preview

Run from `backend_fastapi` in the project virtual environment. These examples only print planned queries.

```powershell
python -m scripts.acquire_indian_kanoon --start 1990-01-01 --end 1990-12-31
python -m scripts.acquire_indian_kanoon --start 2026-12-01 --end 2026-12-14 --court supremecourt --court delhi
python -m scripts.acquire_indian_kanoon --all-dates --query "Consumer Protection Act 2019"
```

The default scopes cover Supreme Court, High Courts, tribunals, the judgments group and laws. Specifying any scope replaces the defaults. Each repeated court or topic is an independent search. A combined filter can be included in a public query phrase. Avoid private information in search terms. Dates are explicit so the same command always identifies the same plan. Use the current date as the upper bound for current acquisition. Date windows request the prior calendar day as a boundary precaution. This can discover adjacent records. IDs are deduplicated across partitions. All-dates mode omits provider date filters for undated materials. Use targeted phrases in addition to the laws group because that filter returned no matches in Phase 2.

## Execution controls

Live operation requires the configured Indian Kanoon token, an existing SQLite repository, authorized retention and attribution arrangements and a separately approved spend. Preview never loads a model or sends a request. After approval, execution requires both `--execute` and a positive `--budget-paise`. The budget covers the lifetime of that plan, including restarts. Different scopes or dates create separate plans with separate allowances. Restarting a completed plan performs no new searches. This is historical discovery. Recurring synchronization and refresh of already known IDs belong to later phases.

Each search attempt reserves 50 paise and each full-document attempt reserves 20 paise before transport, based on [Phase 2 pricing checks](ACQUISITION_PHASE2.md). Reservations include retries, timeouts and empty pages. This is a conservative estimate under those prices. It cannot enforce a provider account balance or cover other clients. Verify prices and any additional account restrictions before live use. Requests are sequential and spaced by at least two seconds by default. Increase `--interval` to meet provider requirements. Never lower it below the applicable provider limit. A rate-limit response pauses the worker. Respect the reported Retry-After before manually resuming. Transient network and server failures have at most three attempts per call.

## Checkpoints and recovery

The configured database path determines the companion progress database, e.g. `nyayaai.db.acquisition.db`. Its separate SQLite lock file prevents overlapping local workers for that repository. Keep these files local, access-controlled and together with the corresponding repository. The progress database records plan inputs, request reservations, UTC activity, date windows, page offsets, provider IDs, search metadata and pending document payloads. Successful publication clears the staged body. The API credential is never stored there.

Use the same plan arguments with `--status` to inspect progress without provider requests. Repeating execution resumes at pending items before the next page. A process crash can leave the recorded status running, but the OS releases the worker lock. If funds are exhausted, resume only after approving a higher cumulative allowance. Use `--retry-unavailable` with execution to retry documents with missing text or HTTP 404/410 responses. For interrupted transfers, the last uncheckpointed request may need to be repeated. A crash after repository commit can count the recovered item as existing.

The worker uses zero-based pages and the returned range, validates continuity, and recursively splits dense date windows when the estimated page count exceeds 1,000. Single-day and unbounded windows at the ceiling, and detected result-count drift, are reported as unresolved. Narrow the provider scope or date interval for a follow-up plan. A malformed range stops the job instead of silently advancing. The provider may reorder documents without changing the total. Finished means the observed pages were traversed. It does not establish exhaustive corpus coverage.

## Publication

Existing official external IDs and legacy provider URLs are skipped. The worker validates full document content and retains source IDs, links, titles, dates, available citations, text and extracted metadata. It does not create a PDF copy. New rows and MiniLM and BGE-M3 vectors commit together. The indexing transaction can occupy SQLite's writer lock during inference, so run heavy acquisition during quiet periods until larger benchmarks are available. A failure rolls back the document and leaves the staged response available for recovery. The worker does not accept uploads. It does not consolidate existing duplicates, refresh legacy partial rows or implement cross-process uniqueness against independent interactive writers. Those are Phase 4 concerns.

## Code and validation

- `backend_fastapi/app/services/acquisition.py` implements transport, budget control, checkpoints and pagination.
- `backend_fastapi/app/services/acquisition_repository.py` publishes through the existing models and chunk indexer.
- `backend_fastapi/scripts/acquire_indian_kanoon.py` provides preview, status and execution modes.
- `backend_fastapi/tests/test_acquisition.py` exercises offline acquisition and recovery.

Run the suite with `HF_HUB_OFFLINE=1` and locally cached MiniLM and BGE-M3 checkpoints using `python -m unittest discover -s tests`. The provider is simulated in these tests.

On 14 December 2026 all 61 backend tests passed. The 125-ID simulation traversed 13 pages using a mock sink. A separate in-memory SQLite test forced an indexing failure, verified rollback, retried the staged body with the real local models and retrieved the committed document. The production database passed quick_check with 158 official rows, 152 distinct provider IDs, 156 complete multilingual indexes and 1,323 chunks. No live acquisition was run.
