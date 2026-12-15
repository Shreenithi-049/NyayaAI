# Indian Kanoon research verification

15 December 2026 · Windows CPU · permanent provider imports disabled

## Current status

The live API, in-app reader and transient Module 2 examination passed in Chrome. The existing local repository remains available. A new live judgment has **not** been committed to the shared repository or verified after a restart. No database migration, model training, bulk ingestion or credit purchase was performed.

## Provider checks

The [API documentation](https://api.indiankanoon.org/documentation/) describes search and document retrieval. The [terms](https://api.indiankanoon.org/terms/) cover display, retrieval use and visible attribution. They do not clearly establish this account's permission for permanent retention and local re-indexing. The [pricing page](https://api.indiankanoon.org/pricing/) lists metered calls and free allowances. The user confirmed a free-only account. Its token matched the local fingerprint. The API returned search and full-text responses. No documented API account permission check was found. Available credit, account classification and per-call balance changes were not independently verified.

Ask [Indian Kanoon API support](https://api.indiankanoon.org/contact/) from the registered account, without including the API token.

> May NyayaAI store full judgments, metadata and embeddings retrieved through user-initiated API searches across restarts, reuse them for local semantic search and display them to authenticated users? Please confirm any retention duration, refresh or deletion obligations, attribution rules and whether this account is limited to free credits with no paid fallback.

Until confirmed keep IK_ALLOW_DOCUMENT_RETENTION and IK_AUTO_IMPORT at zero. Do not enable a positive spending ceiling. The token fingerprint is an account selection check. If the account terms change, disable access by setting IK_FREE_ONLY_TOKEN_SHA256 to off in the launching shell.

## Architecture and routes

Git revision dd71e87 fetched provider hits before local retrieval and attempted synchronous ingestion. The later hybrid path separated live snippets from indexed documents. Its background importer required a positive budget and attempted only one new document. The current implementation reuses the existing authorization, retrieval and transactional publishing services.

- POST /api/lawyer/advanced-research applies court, date, category, act and section constraints. Excerpts may omit relevant terms, so a narrow filter can exclude a relevant case. The history save omits live result cards.
- GET /api/research/search supports local, live and combined searches. GET /api/judge/judgments shares retrieval. Public research queries can reach the provider. Keep confidential information out of queries.
- Normalized queries use MiniLM and BGE-M3 local ranking. The first combined page can skip live calls on an exact identifier, caption, exact title or five strong distinct results, capped by the requested page size. These thresholds are heuristics. Sparse local evidence triggers API retrieval. Explicit live search can still request fresh results subject to the short response cache. Ranking prefers a local copy of a duplicate provider ID.
- The backend calls POST search/ and doc/{id}/. The free-only account path restricts access to those routes. A token change fails closed. Up to 30 responses are reused in memory for 120 seconds for searches and 600 seconds for bodies. Expired entries are discarded on subsequent requests. No new persistent query cache was introduced.
- GET /api/documents/{id}/reader accepts local numeric IDs and ik- provider keys. The reader first looks for a readable stored copy. Otherwise it fetches the full body. Live review uses POST /api/documents/intelligence/private and stored review uses POST /api/documents/{id}/intelligence. Both use the installed CPU models. The private route recomputes analysis for questions. Long judgments can hit size or timeout limits.
- If retention is authorized, the worker handles up to ten unique ranked IDs per search serially. It checks the 4 GiB reserve and rechecks identity under the provider lock. The existing publisher requires a readable body, generates both indexes, and commits each new document with metadata and a load timestamp. Failed indexing rolls back. The worker skips existing records to preserve prior documents and embeddings. Automatic replacement of changed judgments is not enabled. A failed batch or interrupted server may require another search.

## Tests and evidence

| Check | Outcome |
|---|---|
| Real API, consumer rights against defective products | Ten hits. Identical immediate query reused the response. A selected judgment returned 9,208 characters with matching ID. |
| Live Chrome, isolated lawyer login | Three ranked live results. Opened and examined inside NyayaAI. Observed 55 entities and 242 passage predictions. The decision question returned two passages and the follow-up returned one. Answer correctness was not independently scored. |
| Real response, SQLite in RAM | Existing publisher generated two indexed chunks. Original query, consumer protection against defective goods and case title each found the same case. Combined real result IDs collapsed the duplicate and the reader resolved its local key. Transaction rolled back. |
| Memory and storage | Peak backend working set 2,361.07 MiB including the RAM check. 14.69 GiB free at probe time. Low-space and failed-index paths simulated. |
| Offline Chrome | Temporary local index and test accounts. Lawyer, Citizen and Judge navigation, local reader, examination, questions and private scan passed. |
| Automated | 49 backend tests, 16 frontend tests and production build passed. Provider failure, filtered and insufficient cache, rotation, duplicate import, disabled retention and rollback tests use isolated fixtures or mocks. |
| Pending | Real automatic permanent import, persistence after restart, refreshed content and production workload performance. |

## Files and reproduction

Inspected PHASE10_HYBRID_VERIFICATION.md, ACQUISITION_PHASE2.md, the Module 2 reports, Git history, LegalDocument, document_repository, acquisition_repository, semantic_search_service, multilingual_search_service, query_intelligence, multilingual_indexing_service and the Module 2 API. Main implementation and test files touched during this integration are listed below.

- backend_fastapi/app/services — hybrid_search.py, legal_research_service.py, indian_kanoon_service.py, ik_transport.py, ik_ingestion_service.py and search_growth.py.
- backend_fastapi/app/api — lawyer.py and document_reader.py. Existing research.py and judge.py scheduling hooks were reused.
- frontend/src — components/KanoonAttribution.jsx, components/MultilingualDocumentReader.jsx, components/RepositorySearch.jsx, hooks/useSearchResultTranslation.js, pages/lawyer/LawyerResearchShared.jsx, pages/ResearchPage.jsx, pages/CaseDetailPage.jsx, pages/citizen/CitizenLegalResearchPage.jsx and en, hi and ta translations. Existing unmodified provider graphics are served locally.
- Tests — backend_fastapi/tests/test_hybrid_search.py, test_search_growth.py, backend_fastapi/scripts/module2_browser.py, .phase10-tools/module2.cjs and frontend/src/pages/DashboardOutput.test.jsx.

See the [Windows launch, browser and regression commands](TESTING_GUIDE.md). For future acceptance after written authorization, select a previously absent provider ID, record the pre-search counts, trigger one search, wait for indexing, verify exactly one row and complete indexes, restart the backend with live access disabled, search by title and a related query, and confirm the same numeric reader ID and examination results. Repeat the search to verify the counts stay stable.
