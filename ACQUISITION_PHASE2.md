# Phase 2 — Indian Kanoon capability checks and startup isolation

14 December 2026 · Scope ends before historical acquisition.

## Findings

FastAPI lifespan still ensures tables and starts abandoned-job recovery. Startup no longer calls dataset_loader.load_all or initiates seed searches. The legacy loader remains available for explicit invocation. Interactive research, judicial search and lawyer research can still ingest provider responses. No scheduler, new schema or bulk import was introduced.

The [API reference](https://api.indiankanoon.org/documentation/) describes zero-based pagenum, multipage maxpages, a 1,000-page limit, doctypes groups and court identifiers, and fromdate and todate in DD-MM-YYYY format. It lists /doc/, /docmeta/ and /origdoc/ for content, metadata and original court copies. The old documentation link /api/ returned 404. The existing PDF fallback uses /docpdf/, which is unverified. Do not assume an original copy is a PDF.

Eight authenticated single-page POST search probes were issued. Results below reflect provider responses at test time. No probe result was inserted. Reported totals describe search matches and may include overlapping results.

| formInput or scope | Pages | Observed |
|---|---|---|
| doctypes:supremecourt fromdate:1-1-1990 todate:31-12-1990 | 0, 1 | 1–10 and 11–20 of 738, different leading IDs |
| Same dates, doctypes:highcourts | 0 | 1–10 of 10,307 |
| Same dates, doctypes:tribunals | 0 | 1–10 of 1,133 |
| doctypes:laws constitution | 0 | No matches |
| doctypes:laws | 0, 1 | No matches |
| Consumer Protection Act 2019 | 0 | 1–10 of 11,457, including individual statutory sections |

The high court example alone exceeds 1,000 pages at the observed page size. Future acquisition should subdivide dense searches by date and court, verify boundaries, record unresolved windows and deduplicate overlapping IDs. An empty response can omit docs. Never infer that there are no statutes from these negative probes. No exhaustive enumeration, modification feed, stable sort guarantee, token-specific rate limit or bulk retention grant was established.

The [pricing page](https://api.indiankanoon.org/pricing/) lists prepaid search at INR 0.50, document content at INR 0.20, original document at INR 0.50 and metadata at INR 0.02. Multipage search is billed by returned page. Actual account debits and allowances were not inspected. [Provider terms](https://api.indiankanoon.org/terms/) specify prominent attribution including a provider logo for direct display and attribution for integrated uses. Check attribution, licensing, retention permissions and spending limits before any bulk run. No request-rate stress test was performed.

## Private case analysis

Removed only the two identified private uploads, IDs 108 and 109, their two PDF files and their two multilingual rows from the active repository. No associated jobs, entities or exact owner-matched translation entries were found. Backups and historical versions were outside the cleanup scope. SQLite quick_check returned ok. All 158 official rows, 152 unique provider IDs and 1,323 official chunks remain. Of these rows 156 have complete current multilingual indexes and two await backfill.

Both authenticated upload paths now return a request-scoped local PDF review. The regular route retains HTTP 201 and the multilingual route retains HTTP 202 for compatibility. Multilingual processing now finishes in the request and returns null document and job IDs. No status polling is needed. Repeating a PDF initiates a fresh review. The response retains an empty similar_cases array. No external model, repository comparison, background job, saved PDF or new embedding is involved. Multipart processing and optional OCR may use temporary files. The browser keeps the report in component memory. The app requests local translation without persistent cache reads or writes.

The review selects excerpts from one PDF and suggests checks for obligations, dates and provision references. Optional issue text prioritizes passages. These are extractive recommendations, not an exhaustive legal opinion. The current machine lacks OCR dependencies. Supply searchable PDFs for reliable extraction.

## Validation

The regression suite checks startup recovery without seed import, upload isolation, repeat submission, invalid files, private translation and issue focus. The separate extraction pipeline suite uses synthetic provider fixtures for indexing and tests private uploads independently. A Tamil article marker was added after cross-language retrieval initially missed the English fixture. The frontend tests check private translation requests and absence of similar-case output. Full authenticated browser walkthrough and provider-wide acquisition are outside this phase.

Final results on 14 December 2026 were 52 backend tests, 28 frontend tests and six extraction and indexing checks passed. The production frontend build succeeded.
