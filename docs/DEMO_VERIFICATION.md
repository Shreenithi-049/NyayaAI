# NyayaAI demonstration and verification

16 December 2026 · Windows CPU · local development workspace

## Start from the project root

In the first PowerShell window run

```powershell
Set-Location backend_fastapi
$env:HF_HUB_OFFLINE='1'
$env:IK_INTERACTIVE_BUDGET_PAISE='0'
$env:IK_ALLOW_DOCUMENT_RETENTION='0'
$env:IK_AUTO_IMPORT='0'
$env:NYAYAAI_MODULE2_MODELS=(Resolve-Path module2_local/opennyai-760ae7d1).Path
venv/Scripts/python.exe run_local.py
```

In a second PowerShell window run

```powershell
Set-Location frontend
npm.cmd start
```

The API binds to 127.0.0.1 on port 8000. Use the frontend URL printed by npm, normally http://localhost:3000. Keep a single backend process on this laptop.

## Demonstration order

1. Sign in before the session. Open legal research, use the local source where available and search for **bail**. Open **Tabssum vs State Of Haryana**, local document 115. The reader returned 15,363 characters. Avoid the first long judgment when time is short.
2. Select **Examine Document** before the session to warm the local analysis cache for this user. A cold held-out examination took about 90 seconds. Large documents can time out. Keep the original text visible when inspecting extracted passages.
3. Show the court, judge, parties, facts, arguments, provisions and reasoning. Ask “What is the final decision?” and open the source for the numbered dismissal. Follow with “Why did the court make this decision?” and check the cited passages against the original. Ask “Was Exhibit Z99999 admitted?” to show an unknown result.
4. Search **Car related cases**, then **Car theft**, **கார் திருட்டு** and **कार चोरी**. Open a short judgment inside NyayaAI. Live discovery depends on connectivity, account access and available allowance. If unavailable, return to the local bail search.
5. Try **My neighbour's tree fell on my car and damaged it.** and **Someone created a deepfake video of me.** Explain that results may concern a related issue and require human review. Do not claim an exact factual match.
6. For private review use a short digital English judgment or a clear English scan. Compare extracted text to the page before relying on OCR. Switch roles using existing accounts to show the separate dashboards.

## Findings and status

| Capability | Status | Observed result |
| --- | --- | --- |
| Repository | Implemented and tested | 190 document rows and 1,390 chunks in SQLite. Repository statistics reported 183 acquired, 183 indexed, 1,383 public chunks, six aliases, zero failed and zero pending. Jobs and legal_entities tables were empty. Module 2 returns entities in its own analysis. |
| Local retrieval | Implemented and tested | Nine bail results. No local hits for the six vehicle, tree and deepfake queries. Seven bail judgments with full reader text were available in the filtered test. |
| Live and multilingual search | Implemented and tested | Hybrid service returned 10 vehicle, nine theft, five tree and 10 deepfake candidates in the first live run. All three theft languages returned the same first three IDs. Counts describe that run only. The raw API also returned 10 theft hits. Two temporary document reads returned 25,183 and 42,838 characters. |
| Live reader and examination | Implemented and tested | A second six-query run took approximately 13–23 seconds per search. Broad snippets included accidents, a licence, a permit and compensation. A 13,263-character live theft document passed through the reader and private review functions. Hybrid inference returned 150 entities plus facts, arguments, reasoning, provisions and a decision, with no-store set. This was a backend check. |
| Merge, duplicate suppression, unavailable provider | Implemented and tested | Controlled local/live tests covered overlapping identities, filters, budget and outage fallback. The six live examples had no local overlap. |
| Background persistence and indexing | Implemented and tested with fixtures | Empty isolated SQLite database grew from zero to one synthetic document and one complete chunk. Real MiniLM and BGE-M3 ran offline. Repeating the import made one total metadata fetch, and subsequent local search found the document. Separate tests exercised multi-document import, disk reserve, opt-out and rollback. |
| Permanent provider growth | Blocked | No account-specific permission for durable copies and embeddings was established. No live result was added. The free-only token fingerprint matched. This does not independently verify billing or storage rights. No paid ceiling was enabled. See [provider confirmation request](module2/LIVE_RESEARCH.md). |
| Taxonomy and scenario handling | Partially implemented | 25 configurable domains with issues, case types, aliases and retrieval vocabulary. Rules cover selected everyday scenarios. Unrecognized text still uses existing semantic search. The catalogue is a search aid, not an authoritative statutory mapping. Comprehensive coverage, multilingual equivalence outside tested phrases, and precision across domains remain unverified. |
| Local examination | Implemented and tested | An in-memory database copy supported search, reader and examination of document 115. Hybrid inference returned 133 entities including court, judge and petitioner, 56 facts passages, 20 argument passages, 106 reasoning passages, four provision passages and one decision. These are classifier outputs, not verified accuracy counts. Three separate held-out judgments passed source offset and decision checks. |
| Contextual questions | Partially implemented | Document 115 returned one dismissal excerpt, three related reasoning passages, four provisions and five arguments. Supporting evidence and the absent exhibit returned unknown. An evidence follow-up and explicit reliance passed on synthetic text. Related passages still need review. |
| Private uploads | Implemented and tested | Digital English and raster English, Hindi and Tamil PDFs all returned 201 with storage false. The digital English dismissal was recovered. Scanned English passed private hybrid review. |
| Multilingual OCR | Partially implemented | Direct English and Hindi short scan text matched after normalization. Tamil contained recognition errors. Full Tamil and Hindi examination and long or noisy scans remain unverified. |
| Role access and dashboards | Implemented but not fully tested | Isolated login, token, protected dashboard and role checks passed for Citizen, Lawyer and Judge. All nine frontend suites passed. Full browser navigation, OTP and unrelated tools were not exercised end to end. |
| Production restart after provider acquisition | Pending | Requires storage permission and an authorized live insert. |

## Why growth changed

Revision dd71e87 scheduled ingestion for accepted results and could persist during detail retrieval. In 9161568 hybrid search separated temporary reads from storage and the manual add route required retention authorization. The uncommitted workspace already reconnected background tasks for research, judicial and lawyer results and supported a pinned free account. Retention was unset and therefore disabled. Other gates include local-only mode, sufficient cached matches, import opt-out, token or budget restrictions, disk reserve, existing canonical IDs and full-body/index validation. No startup acquisition is scheduled.

## Changes in this session

- Under backend_fastapi/app/services, legal_topics.json and query_intelligence.py define the catalogue, issue matching, bounded planning, evidence checks and diversity ordering. hybrid_search.py connects them to local and provider retrieval, aligns theft phrases across languages and limits reranking text. embedding_service.py shares one MiniLM instance per process.
- dataset_loader.py replaces the fixed direct HTTP seed path with explicitly selected, guarded searches. search_growth.py limits full-document attempts while skipping existing identities. Default IK_IMPORT_LIMIT is three, bounded from zero to ten. NYAYA_EXPANSION_TERMS defaults to six and is capped at twelve. Manual load_all uses IK_SEED_DOMAIN, optional IK_SEED_TOPIC and IK_SEED_QUERIES, default two and maximum five. No domain means no seeds. The importer uses the configured application database session factory. No historical acquisition ran.
- module2.py recognizes numbered dispositions. module2_reading.py handles evidence reliance, arguments, reasons and missing decisions. app/api/module2.py versions cached results so corrected extraction is used.
- Under frontend/src, pages/DashboardPage.js removes count polling and uses hybrid coverage wording from i18n/translations/en.json, hi.json and ta.json. config/modes.js uses NyayaAI wording. services/researchService.js allows 120 seconds for CPU research. Source attribution remains visible.
- Backend tests test_dataset_startup.py, test_search_growth.py, test_hybrid_search.py, test_module2_reading.py and test_demo_roles.py cover the changed paths. Frontend researchService.test.js checks the timeout. README.md documents the import bound. This report records the run.

## Recovery and verification

Private backup folder on this laptop is `%TEMP%\NyayaRestore-lchmhhiz`. Keep it private and move it to durable private storage before clearing temporary files. workspace.zip passed CRC checks for 465 entries including tracked and untracked source, configuration and 112 upload entries. nyayaai.db is a SQLite online backup with integrity_check equal to ok. A supplementary deployed-models.zip passed CRC checks for the deployed NER and role models, tokenizers and OCR packs. Git history, dependency folders, ignored training datasets and external model caches remain in place and are not duplicated in these archives.

Stop both servers before recovery. Extract the archives into a fresh private directory. Compare and restore only required files. Place the database snapshot in the fresh backend_fastapi folder as nyayaai.db. Never combine it with WAL or SHM files from another database. Keep the current workspace intact until the restored copy passes checks. No Git reset or migration is needed. Comparison against the snapshot found unchanged legal document, multilingual index, user, analysis cache and translation rows. The active database has 316 translation cache entries. No model training, model download, corpus reindex or Git push was performed.

The final targeted backend run passed 59 tests. The frontend passed 35 tests. Backend negative cases deliberately simulate broken PDFs and indexing errors. A test client emitted an unclosed stream warning. Run the following from the backend window with the offline settings above.

```powershell
venv/Scripts/python.exe -m unittest tests.test_demo_roles tests.test_citizen_chat tests.test_dataset_startup tests.test_hybrid_search tests.test_search_growth tests.test_module2 tests.test_module2_reading tests.test_document_reader tests.test_multilingual_search tests.test_private_analysis tests.test_acquisition
```

From frontend run `npm.cmd test -- --watchAll=false --runInBand`.
