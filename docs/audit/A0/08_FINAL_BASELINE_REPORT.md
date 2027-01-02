# NyayaAI A0 final baseline report

28 December 2026 · Evidence consolidated from the 27 December [technical baseline](07_BASELINE_SUMMARY.md) and earlier developer records.

**Release decision:** Resolve privileged registration first. Verify data isolation and evidence quality before expanding the corpus or adding decision-support modules. The available records do not establish professional reliability.

## 1. Evidence and architecture

**Source evidence** describes reachable code. **Snapshot evidence** describes the local SQLite aggregates in report 04. **Historical observations** below come from earlier browser, API and model runs, including controlled fixtures. **Current manual evidence** is absent from the [A0 plan](06_MANUAL_TESTING_PLAN.md). All 26 rows have blank English, Hindi and Tamil observations. No new execution or developer sign-off is claimed. Deployment credentials, running database and service availability remain unverified.

The [architecture audit](01_ARCHITECTURE_AUDIT.md) maps 33 React routes including the wildcard and 59 FastAPI handler registrations. React Router, role guards and i18next drive the UI. Two Axios clients target localhost port 8000 under /api and attach a locally stored bearer token. FastAPI resolves JWT identity and database roles. SMTP supplies registration codes. SQLAlchemy accesses SQLite in the inspected configuration. Repository filters select representative public records. Search combines local evidence with conditional Indian Kanoon requests. Uploads can be processed in memory independently of persistent jobs. Translation caches, report storage and optional ingestion introduce separate write paths.

## 2. Dashboard inventory

The [feature inventory](02_FEATURE_INVENTORY.md) traces each action to its service. These are UI counts, with runtime acceptance tracked separately.

|Role|Primary cards|Functions|
|---|---:|---|
|Citizen|6|C1 assistant, C2 research, C3 repository, C4 PDF case analysis, C5 lawyer discovery with profile and case details, C6 editable draft and PDF|
|Lawyer|5|L1 advanced research, L2 argument research, L3 citation finder, L4 shared assistant, L5 case intelligence including brief and L5b similarity|
|Judge|4|J1 comparison, J2 precedent analysis and citation graph, J3 reasoning extraction, J4 synthesis|

Each dashboard adds repository and PDF shortcuts. These repeat Citizen destinations. Lawyer recent activity L6 is a widget. Shared functions include reader, downloads, document Q&A, input transliteration and output language selection. The alternate comparison S8 has a separate authentication risk.

## 3. Models, algorithms and execution status

The [model inventory](03_MODEL_ALGORITHM_INVENTORY.md) gives source paths, revision pins and failure branches. The following evidence verifies wiring and stored artifacts. No model was loaded for this report.

|Path|Implementation evidence|Verification boundary|
|---|---|---|
|Dense and lexical retrieval|BAAI/bge-m3 normalized 1,024-dimensional chunks, all-MiniLM-L6-v2 document embeddings with 384 dimensions observed, NumPy cosine, strongest chunk per document, term expansion, provision and title matching, rule-based reranking and deduplication|Stored dimensions and index correspondence checked. Exact weight provenance and current inference unknown. No learned cross-encoder or BM25 engine identified.|
|Document processing|PyMuPDF extraction, optional Tesseract OCR, script and quality heuristics, pattern NER, weighted document classification, BERT token and sequence classifiers for entities and judicial roles|Historical samples below. Model failure can trigger rules. Entity persistence and private review are separate.|
|Reading and professional tools|Extractive passages, sentence cues, word-set overlap, MiniLM section comparison, citation string and assertion checks|No independent subsequent-treatment service established. A located reference alone cannot prove support.|
|Language|IndicTrans2 en-indic and indic-en distilled 200M, indic-indic distilled 320M, glossary and cache, IndicXlit for Romanized input|Cache history and selected earlier runs only. Direct Hindi–Tamil output quality unknown.|
|Generation|Gemini selected, OpenAI adapter unselected. Structured planning and answers use retrieved evidence and source checks.|A0 found no visible provider key. Prior live use occurred under other execution conditions. No current provider test.|

## 4. Corpus and FAISS

The [read-only dataset audit](04_DATASET_FAISS_AUDIT.md) reports backend_fastapi/nyayaai.db at 71,258,112 bytes for the expected launch directory. Its court, year and table breakdowns remain the reference.

|Measure|Snapshot|
|---|---|
|Raw documents|190 comprising 161 JUDGMENT, 15 LANDMARK_CASE and 14 ACT|
|Source distribution|121 explicit Indian Kanoon, 37 legacy Indian Kanoon URLs, 28 Dattam high court, 4 Dattam supreme court|
|Identity|189 valid rows, one nonnumeric ID, six surplus provider rows, 183 representatives. Unique legal matters across providers unknown.|
|Content|47 raw rows and 40 representatives lack a primary body. 142 distinct nonblank raw bodies, one exact duplicate surplus. 143 raw rows lack citations.|
|Index|1,390 BGE-M3 chunk mappings covering all 190 rows. No missing document vectors, orphan chunks or slice mismatches found. Chunks use 6,000 characters with 500 overlap.|
|Language|Index heuristic gives 180 English, 9 Hindi and 1 Tamil document. All 190 detected_language fields blank. Chunk labels total 1,336 English, 52 Hindi and 2 Tamil.|

No FAISS integration or index file was identified. FAISS type, vector count and mapping are unavailable. The 1,390 vectors belong to SQLite. Indexing can use descriptions or titles when bodies are absent. Commercial coverage remains unknown. A broad substring matched 28 records while the narrower phrase screen matched zero.

## 5. Functionality and acceptance evidence

The developer matrices mix browser automation, live calls, API tests and synthetic checks. Their outcomes apply only to the recorded checks. No separate completed A0 human walkthrough was located. Blocked items remain open.

|Historical record|Recorded outcome|A0 mapping and unresolved scope|
|---|---|---|
|[Citizen matrix](../../CITIZEN_TEST_RESULTS.md#manual-acceptance-matrix) and [16 December continuation](../../CITIZEN_ACCEPTANCE.md)|66 rows, 7 pass, 3 fail, 56 blocked or incomplete. EN/HI/TA-01 navigation and -14 invalid PDF recovery passed within scope. EN-22 shared reader passed. All three -11 rows failed the same whole-Act check. One result led with section 18 and another group was empty.|C2–C4, S3–S4, A0-05/10/11. Repeated locale rows include shared API checks. Draft C6 remains unverified.|
|[Lawyer matrix](../../LAWYER_ACCEPTANCE.md) and [17 December run](../../LAWYER_TEST_RESULTS.md)|19 rows, 10 pass, 2 fail, 7 blocked. Browser authenticated in three locales. Five workflows per locale returned 15/15 HTTP 200 using English synthetic input. L5-01 assistant and UX-01 translation failed.|Historical L4 brief maps to A0 L5. Historical L5 assistant maps to A0 L4. A0-04/07/10. Independent ranking, professional review and cross-account chat remain open.|
|[Phase 10 browser verification](../../../PHASE10_HYBRID_VERIFICATION.md)|All three roles retrieved the expected named case across five query variants. One Lawyer translation request failed.|C2, L1 and Judge search, A0-05/10. One known target cannot certify J1–J4. No completed Judge-specific A0 acceptance matrix located.|
|Citizen owner checks and Lawyer RBAC-01|Historical isolated checks denied another user's reader, analysis, download and deletion requests and denied non-lawyers access to lawyer history and briefs.|A0-01/02/03 remain open. These checks did not cover privileged registration or every job, metadata and entity route.|

The 17 December report records **159 backend and 48 frontend automated tests passed**. Neither suite was rerun. Mocked assistant checks and successful HTTP requests do not establish legal quality. No aggregate pass rate is inferred across different snapshots.

## 6. Preliminary measurements

|Question|Available measurement|Interpretation|
|---|---|---|
|Retrieval precision|The [24-query pool](../../citizen-review-search.json) spans eight groups and three languages. Independent relevance labels remain pending.|Precision@5, recall@10, MRR and nDCG cannot be calculated reliably. Unlabeled results cannot be counted as irrelevant.|
|Citation coverage|The Citizen continuation reports **0 of 6 live salary answers** with a verified source. The database has 47 of 190 rows with a nonblank citation field.|Answer coverage for one conversation topic and metadata completeness are separate. Neither measures correctness of citations. No reviewed claim-to-authority denominator exists.|
|Response quality|English salary follow-ups repeated advice. A later Hindi run gave distinct explanations. The Lawyer controlled probe excluded an unrelated bail fixture from support, primary authority and similarity and isolated the operative dismissal.|Useful negative controls for A0-07. No representative usefulness, hallucination or legal correctness score.|
|Extraction|The Citizen continuation reports exact-span English NER precision 75.94%, recall 83.85%, F1 79.70% on the first 100 held-out examples with 192 gold spans and 212 predictions.|Historical ordered English sample only. These figures cannot be transferred to retrieval, scanned PDFs or multilingual legal answers.|

## 7. Multilingual status

English, Hindi and Tamil UI resources and output controls are wired. Input script, translated report prose and legal source text can differ. Historical navigation succeeded in each locale. English fixtures inside translated UI leave native-language workflows open. The [original OCR sample](../../CITIZEN_TEST_RESULTS.md) matched one rendered sentence each in English and Hindi. Tamil had two incorrect words out of three. This tiny sample warrants retesting with natural scans. Check names, negation, dates, citations, page offsets, direct Hindi–Tamil translation and exported PDF glyphs with fluent reviewers.

## 8. Static content and fallback behavior

Dashboard Active and Ready labels come from translations without health checks. Drafts use fixed sections and bracketed prompts. Research exceptions can leave provisions empty. English guide answers cover limited offline help. Judicial ratio can fall back to summaries or final sentences. Reasoning confidence is fixed at 0.82 or 0.55. Synthesis uses conflict keywords and templated prose. These scores lack demonstrated calibration. No confirmed fictional live case was established. Rules-only document analysis and partial search responses require visible warnings.

## 9. Dependencies and failures

- Historical Lawyer browser run with external hosts blocked recorded three assistant HTTP 503s and twelve translation HTTP 503s. Translation uses local models. The record does not isolate the cause of every failure. Citizen Hindi generation encountered two overloads before recovery.
- Indian Kanoon supplies live search and documents. Historical raw hits did not resolve whole-Act coverage. Public S3 sources feed ingestion. Quotas, retention permissions, current downloads and freshness remain unverified.
- eCourts historically provided advocate appearance names. Professional identity and contact verification remained blocked. Appearance counts cannot establish qualifications.
- SMTP delivery, deployed model files, OCR language packs and optional OpenAI availability remain unverified. No current outage was independently reproduced.

## 10. Prioritized findings

IDs and priorities follow [implementation gaps](05_IMPLEMENTATION_GAPS.md). Historical successes above do not close these issues.

|Priority|ID|Finding and next check|
|---|---|---|
|P0|A0-01|Registration appears to accept ADMIN and professional roles through email verification. Restrict public grants and review existing privileges. No exploit was run.|
|P1|A0-02|Verify object ownership across jobs, entities, metadata, retries and corrections.|
|P1|A0-03|Redact URLs and exception details. Verify history disclosure and report retention.|
|P1|A0-04|Validate provider configuration and expose unavailable generation before submission.|
|P1|A0-05|Separate metadata leads from full authorities. Address whole-Act coverage and source typing.|
|P1|A0-06|Qualify inferred holdings and conflicts. Remove reliance on fixed confidence.|
|P1|A0-07|Separate citation occurrence, claim support and later treatment. Require pinpoint review.|
|P1|A0-08|Verify missing bearer token on alternate comparison S8 separately from Judge J1.|
|P1|A0-09|Distinguish partial provider or research failure from genuine empty results.|
|P2|A0-10|Validate entity boundaries, OCR, translation completeness and fallback notices.|
|P2|A0-11|Separate private upload responses from persistent job contracts.|
|P2|A0-12|Replace static readiness claims and identify incomplete templates.|
|P2|A0-13|Review public model endpoints, resource limits and browser token storage.|
|P3|A0-14|Consolidate duplicated HTTP configuration and verify unused component candidates.|

## 11. Recommended correction order

1. Close A0-01, verify A0-02/03 and review A0-13. Run T01–T04 with disposable identities and isolated fixtures.
2. Restore observable service behavior and authenticated comparison under A0-04/08/09/12. Exercise unavailable, partial and empty responses.
3. Freeze the corpus and ranked lists before changes. Obtain independent relevance judgments, reconcile disagreements and measure the baseline. Address A0-05/07/06, then repeat identical queries and review judicial outputs before expanding coverage.
4. Resolve A0-10/11 using native-language documents, realistic scans and report exports. Complete all role journeys, then address A0-14 and rerun regression checks before Phase 2.

## 12. Limitations and conclusion

Record build, configuration, fixture, role, language, observed outcome and reviewer for each open [manual test](06_MANUAL_TESTING_PLAN.md). Prioritize Judge-specific outputs, draft exports, private-data isolation, source fidelity and provider recovery. Preserve blocked and unexecuted statuses until direct evidence exists. Reconcile the live database and deployed models with the snapshot before comparing scores.

**Baseline audit status — complete with documented limitations.** The technical snapshot and available historical records are consolidated. Current manual acceptance, independent legal evaluation and production readiness remain open.
