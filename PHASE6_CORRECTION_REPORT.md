# NyayaAI Phase 6 correction report

13 December 2026 · Local Windows workspace · Acceptance remains open

## Generalization and Unseen Query Evaluation

**Acceptance remains open.** The adaptive search identified more cases where it should ask for clarification or withhold results. It lost three positive top-three matches compared with BGE-M3 alone. The results do not establish universal legal coverage.

### What changed

The shared [query planner and ranker](backend_fastapi/app/services/query_intelligence.py) normalizes input, parses identifiers, case captions, provision numbers, court and year constraints, and splits compound queries. It uses source vocabulary for bounded spelling suggestions and IndicXlit for selected unfamiliar Latin phrases. It compares original and expanded representations against BGE-M3 chunks. The shared research service also scores Latin queries with MiniLM in its own vector space. Evidence thresholds can return fewer than the requested count. No legal topic list controls eligibility.

Research, citizen chat retrieval, library search, judgment selection, comparison searches, lawyer reports, case briefs, synthesis and precedent discovery use these paths. Native-script search and library search use the multilingual index. The integrated research endpoint also ranks Indian Kanoon responses. The site locale continues to control presentation. Phase 5 chat retains its separate planning and evidence-based answer stages. Document processing and translation reuse the existing models. No training or paid service was added.

Advocate discovery requires a provider-verified identity with a registration and council or an official profile URL, plus a matching case with a CNR. Repeated CNRs count once. Name-only records cannot establish identity. The precedent graph now requires the target citation in the source text. Unknown paragraph numbers stay unset. Citation preparation shows retrieval relevance without estimating citation frequency from generic words.

### Method

The [development probes](backend_fastapi/evaluation/development.json) and [23 held-out queries](backend_fastapi/evaluation/heldout.json) are separate. I wrote the held-out set after implementing the retrieval rules. No held-out labels enter production ranking. I did not tune thresholds on these results. Labels are provisional and lack independent legal review. From backend_fastapi, run `python -m evaluation.run` with the project environment and local models. The [runner](backend_fastapi/evaluation/run.py) opens nyayaai.db read-only and compares two searches on the official collection. The baseline bypasses query planning and uses raw multilingual similarity. The adaptive arm calls SemanticSearchService.retrieve. The [per-query results](backend_fastapi/evaluation/results.json) include local IDs, titles, first matching rank, strategy and concept evidence. IDs depend on the database snapshot.

A positive check looks for the expected pattern in the first three titles or excerpts. A negative check requires the expected status and zero rows. These checks can miss relevant passages, count incidental mentions or miss a secondary issue. They measure retrieval on this collection, without live Indian Kanoon expansion. They do not measure legal correctness. The comparison evaluates expansion and reranking together and cannot isolate their individual effects.

| Check | BGE-M3 | Adaptive |
|---|---:|---:|
| Positive first result | 6/19 | 6/19 |
| Positive top three | 11/19 | 8/19 |
| English top three | 5/8 | 4/8 |
| Tamil | 2/2 | 1/2 |
| Hindi | 2/3 | 2/3 |
| Tanglish | 0/2 | 0/2 |
| Hinglish | 1/2 | 0/2 |
| Mixed script | 1/2 | 1/2 |
| Clarification | 0/1 | 1/1 |
| Missing evidence | 0/3 | 3/3 |

Speech matched in 3/6 adaptive searches. Tamil and Hindi shared all three IDs, but only the Tamil excerpts passed the term check. Neither Romanized speech query survived filtering. Privacy passed 2/2 including the misspelling. Constitutional references passed 3/4 including the named case and both provisions. The AIR citation returned no match. The development citation 2024 INSC 113 returned one exact header match after fixing a second ranking pass. The two synthetic missing identifiers returned no documents.

Employment plus medical disclosure, tax, environment, arbitration, family and finance passed 0/8 combined. Seven of 19 positives returned no results. Four more returned rows without the expected text. The employment query split into multiple issues but failed the evidence check. The finance result contained generic terms. Recurring snippet terms identified privacy, freedom and expression with source IDs but also included words such as “should”. These hints cannot establish a legal domain or applicable law. Broader source coverage, independent passage labels and a fresh validation split are needed before adjusting the relevance thresholds.

### Other verification and gaps

The backend suite passed 41 tests and the frontend passed 27. The production build succeeded. [Regression tests](backend_fastapi/tests/test_query_intelligence.py) cover script variants, identifier boundaries, filters, graph evidence, deduplication and simulated advocate records. One matching verified identity survived duplicate and unrelated cases. Missing identifiers, unverified identities, string-only names and invalid CNRs were rejected. This gives no live advocate accuracy estimate. The provider can supply only names, which leaves no verified matches. Model and provider failures have separate messages in discovery.

The translation evidence below covers visible rendering and source preservation. The held-out run did not evaluate translated answers, legal equivalence, live chat generation or complete authenticated workflows across all roles. Court and date parsing is strongest in English. Existing report heuristics for procedural stages, favorability and opposing authorities still require review. The backend also reported missing OCR dependencies. Scanned PDFs were outside this run.

### Live lawyer search follow-up

The eCourts partner API supplied strings for petitioner and respondent advocates. The revised page separates names attached to court records from verified profiles. A name alone never creates a profile. Search checks case metadata and provider keywords, which may be machine generated. Users can open the case by CNR. The app sends eligible short issue phrases with no matches and the locale to the configured Phase 5 provider for an English retry. The advocate and location fields are excluded. The search page displays any translated query.

On 13 December the final live service check examined 25 cases per query. “nila mosadi” initially returned no cases. The translated query “land fraud” yielded nine matching records. “criminal lawyer” yielded ten displayed records. Neither sample established verified identities. These are screenshot regression checks outside the held-out set. The backend suite passed 43 tests and the frontend suite passed 28 including a mocked page test. The live service check did not exercise an authenticated browser session.

## Outcomes and evidence

The actual React case page rendered the stored English provision at /research/case/1860699 through clause (g) in Tamil and Hindi. Switching back to English and selecting Original both restored the source. The rendered record was a statutory provision. The two chips represented Section 18 and its parent Act. No facts or final judgment appeared. No clean, independent summary existed for this row. The page presents the statute without inventing a summary or a plain-language explanation.

| Browser check | Evidence |
|---|---|
| Earlier frontend while translation was pending | [Tamil loading state](phase6-evidence/phase6-before-ta.png) |
| Corrected provision | [Tamil](phase6-evidence/phase6-after-ta.png) · [Hindi](phase6-evidence/phase6-after-hi.png) · [English](phase6-evidence/phase6-after-en.png) |
| Citizen search using two public records per language | [Tamil](phase6-evidence/phase6-search-ta.png) · [Hindi](phase6-evidence/phase6-search-hi.png) · [English](phase6-evidence/phase6-search-en.png) |
| Hindi judgment, Indian Kanoon 121499464 | [Judgment](phase6-evidence/phase6-after-judgment-hi.png) |
| Rendered first-page PDF samples | [Tamil](phase6-evidence/print-ta.png) · [Hindi](phase6-evidence/print-hi.png) |

The browser ran the actual components, i18next and language provider in an isolated local harness. It used the case serializer on real database records, a temporary cache and the existing FastAPI translation handler with a test identity. The search harness replayed two public rows from each local retrieval. The English sample omitted the initial local records and used cleaned descriptions. This did not exercise login, the dashboard shell, live Indian Kanoon calls, the full case endpoint's related-case/AI enrichment or all ten cards per query. The before screenshot captures the earlier UI in progress, not the historical production incident. The isolated search harness lacked the decorative hero background.

## Follow-up on the Section 19 reader

The screenshot of /research/case/1130386 showed 0/6 ready with no job running. React Strict Mode cleanup cancelled the job while leaving the view marked as started. Selecting Tamil explicitly when the effective site locale was already Tamil also cancelled work without a target change. Cleanup now clears both markers. Matching selections preserve active requests. The reader translates display titles separately from party names and citations and shows partial paragraphs while remaining segments run.

The local model translated all six stored segments in three batches taking roughly 37, 46 and 31 seconds. An isolated Strict Mode Chrome check replayed these real outputs and selected Tamil during inference simulation. The [reader screenshot](phase6-evidence/section19-reader-ta.png) shows 6/6 complete and the PDF action enabled. This check did not use a live signed-in session. A regression test covers the cancellation and automatic restart behavior.

## Diagnosis

* No HTTP service was listening on port 8000 at initial inspection. All three IndicTrans2 model directories existed. A direct cold Tamil request reached the old 75-second deadline. A separate stack sample showed substantial time importing Torch and Transformers. Warm title, source and Act translation to Hindi completed in about 3.4 seconds. The original backend returned failures on the opening passage in both target languages.
* Instrumentation isolated the segment “18.”. Sentence splitting sent the number to inference, then the target-script validator rejected it for having no letters. One failure invalidated the batch. The UI retained source text and its output hook stopped following consecutive failed batches. No evidence indicated a wrong language-code mapping or English cache reuse.
* The sample's stored summary was a generated NyayaAI report with repeated metadata, facts and judgment headings. The description ended mid-word. The source judgment_text contained the actual provision. Existing detail code already recognized this statutory heading and filtered the generated summary. Other retrieval paths could still expose those artifacts. The original search hook also cut non-title fields to 500 characters.
* The 396,866-character judgment had table-of-contents entries in case_facts. Its entity list included sentence fragments ending in Act. Some extracted reasoning, issue and order lines were incomplete in storage.

## Changes

LanguageContext retains the site preference in nyayaai_language. i18next supplies labels. Query script selects the existing MiniLM or BGE-M3 search path. Ranked records retain original titles, IDs, scores, citations, links and dates. Display hooks translate after ranking, use source-script detection per segment, ignore stale work and restore originals without a second search. The model tags remain eng_Latn, tam_Taml and hin_Deva.

The existing authenticated translation API accepts texts, automatic or explicit source, target and protected terms. The client checks returned language, array length and nonblank strings. The service validates generated prose, bypasses numeric-only segments, preserves lettered clauses, multi-letter section suffixes and common currency formats, and rejects incomplete batches before caching. The existing versioned legal glossary, single Windows worker, deduplication, user-scoped persistent cache and model revision keys remain in place. The cache format changed to invalidate earlier segmentation. The default backend deadline is 100 seconds per request, below the 120-second browser timeout. Cold start and long queues can still be slow.

The detail page prioritizes the title. It renders distinct overview and summary text, translated reference labels and progressive statutory text. Large statutes above 12,000 characters use the paged reader. Visible reader pages load in batches, with original, translated, side-by-side and browser print options. Case sections retain the original when translation fails. A rejected batch can be retried as individual passages, and retry reuses completed passages. Search translates full supplied fields in batches. The search API still deliberately supplies bounded excerpts. Display classification uses source metadata and heading patterns with a neutral fallback. The extraction fix follows an exact repeated heading for table-of-contents facts and warns that extracted excerpts can be incomplete.

| Surface | Integration and checks |
|---|---|
| Citizen | Research and case browser checks. Library card titles, courts, tags and descriptions use shared output. Upload analysis, discovery, drafts and chat sources use field allowlists. Phase 5 planner instructions prefer the locale unless the user requests another language. Live LLM behavior remains unverified. |
| Lawyer | Shared research, reader, upload comparisons, report titles and court labels use localized display values. Advanced report component exercised with a mocked response. |
| Judge | Judgment picker, comparison, precedent and synthesis use shared display fields. Synthesis component exercised with a mocked response. |

## Official API repository

The repository is a query over legal_documents, with no separate membership rows. The new inclusion rule accepts Indian Kanoon ingestion records with an external ID and ownerless legacy Indian Kanoon HTTPS document URLs. It excludes uploads at query time for list, count, category, public detail, shared research, comparison and similar-document paths. Public multilingual search and chat explicitly use the official-only option. Internal document processing retains access to private data. Admin upload copy and repository actions now reflect the separation.

The local database had 150 rows, including two user PDFs. The shared list, count and category totals each returned 148 after filtering. FastAPI TestClient returned 404 for uploaded IDs 108 and 109 and 200 for public ID 137. Uploads are removed from shared repository membership, including future uploads. Private records, source files, processing history and embeddings were retained. No database reset, physical deletion or reindexing occurred. SQLite runtime sidecars nyayaai.db-shm and nyayaai.db-wal changed during the session and were left intact to avoid damaging live data.

## Test results and limits

The final read-only retrieval run matched the initial top-ten IDs in the same order for each query. All 30 returned rows passed the official-source check. The local results below exclude live Indian Kanoon network retrieval.

| Query language | Results | First two IDs | Rank of 1860699 |
|---|---:|---|---:|
| English | 10 | local-6, local-5 | 5 |
| Tamil | 10 | 1130386, 1860699 | 2 |
| Hindi | 10 | 1130386, 485875 | 5 |


* 33 backend unittest checks passed. The standalone multilingual retrieval suite passed 23/23, and Phase 4 passed 6/6 including simulated OCR. These standalone suites ran before the official-only extension. Pytest was unavailable, so the existing script runners were used. The environment logged missing OCR dependencies. Live scanned-document OCR remains unverified.
* All 27 frontend tests passed across six suites. The production build compiled successfully. Browser failure injection retained the originals, localized the error and exposed Retry. Retrying rendered translated results. Automated rapid switching checked order, query and navigation without repeating retrieval.
* Hindi judgment testing showed translated title, court, facts, legal issues, expanded arguments, reasoning and decision, with 2024 INSC 113 and Section 80GGC preserved. The complete long reader and every page of the PDF were not translated end to end.
* Chrome printed the reader's HTML template with actual translated public provision passages. Both PDF samples embedded Nirmala UI, and the rendered first pages showed Tamil and Devanagari glyphs. The signed-in download buttons and original PDF provenance were not verified. The existing case download path may generate a PDF when no source PDF exists.
* The revised opening sentence retained discretionary language in a spot check. Machine output can still misinterpret clauses, negation, names and fragmented passages. Script checks cannot certify legal fidelity. All translations are unofficial. Entity extraction and classification are heuristic. No new NER model was introduced.

## Manual acceptance steps

1. Start the backend from backend_fastapi with the project virtual environment and python run_local.py. Start the frontend from frontend with npm start. Sign into each dashboard.
2. Search for “குடும்ப வன்முறை தொடர்பான சட்டங்கள்”, “घरेलू हिंसा से संबंधित कानून” and “Domestic violence protection laws” in the corresponding locales. Check every result, expanded summaries and original citations. Record the IDs and scores. Change the locale without resubmitting and confirm the order stays fixed.
3. Open /research/case/1860699. Switch English → Tamil → Hindi → English. Check the title, Act and number, all clauses, Original, retry and refresh. Confirm the page never presents a judgment template.
4. Open /research/case/121499464. Expand arguments and reasoning, page through the reader, compare originals, stop and resume, then inspect print output and original downloads. Simulate a failed translation request, restore connectivity and retry.
5. Test the library, analysis, lawyer tools, judge comparison, chat language overrides and source excerpts in each locale. Upload a test PDF for analysis, verify it remains available to its owner and confirm it never appears in the shared repository, category totals or public searches.

## File inventory

Modified project files

- PHASE6_IMPLEMENTATION_STATUS.md
- backend_fastapi/app/api/documents.py
- backend_fastapi/app/api/judge.py
- backend_fastapi/app/api/multilingual_search.py
- backend_fastapi/app/api/research.py
- backend_fastapi/app/core/config.py
- backend_fastapi/app/repositories/document_repository.py
- backend_fastapi/app/schemas/multilingual_search.py
- backend_fastapi/app/services/cached_translation_service.py
- backend_fastapi/app/services/case_brief_service.py
- backend_fastapi/app/services/citizen_chat_service.py
- backend_fastapi/app/services/document_display_type.py
- backend_fastapi/app/services/document_service.py
- backend_fastapi/app/services/judgment_comparison_service.py
- backend_fastapi/app/services/legal_document_presentation.py
- backend_fastapi/app/services/legal_translation.py
- backend_fastapi/app/services/multilingual_search_service.py
- backend_fastapi/app/services/semantic_search_service.py
- backend_fastapi/app/services/translation_service.py
- backend_fastapi/tests/test_document_display_type.py
- backend_fastapi/tests/test_legal_translation.py
- frontend/src/components/MultilingualDocumentReader.jsx
- frontend/src/components/MultilingualDocumentReader.test.jsx
- frontend/src/components/RepositoryDescription.jsx
- frontend/src/components/SearchTranslationControls.jsx
- frontend/src/hooks/useLocalizedOutput.js
- frontend/src/hooks/useLocalizedOutput.test.jsx
- frontend/src/hooks/useSearchResultTranslation.js
- frontend/src/i18n/translations/en.json
- frontend/src/i18n/translations/hi.json
- frontend/src/i18n/translations/ta.json
- frontend/src/pages/CaseDetailPage.jsx
- frontend/src/pages/CaseResearchUploadPage.js
- frontend/src/pages/DashboardOutput.test.jsx
- frontend/src/pages/DocumentReaderPage.jsx
- frontend/src/pages/JudgmentComparisonPage.jsx
- frontend/src/pages/RepositoryPage.js
- frontend/src/pages/ResearchPage.jsx
- frontend/src/pages/UploadPage.js
- frontend/src/pages/citizen/CitizenAskQuestionPage.jsx
- frontend/src/pages/citizen/CitizenAskQuestionPage.test.jsx
- frontend/src/pages/citizen/CitizenLegalRepositoryPage.jsx
- frontend/src/pages/citizen/CitizenLegalResearchPage.jsx
- frontend/src/pages/judge/JudicialIntelligencePages.jsx
- frontend/src/pages/lawyer/LawyerResearchShared.jsx
- frontend/src/services/documentReaderService.js
- frontend/src/utils/documentReader.js

New files

- PHASE6_CORRECTION_REPORT.md
- backend_fastapi/tests/test_repository_sources.py
- phase6-evidence/phase6-after-en.png
- phase6-evidence/phase6-after-hi.png
- phase6-evidence/phase6-after-judgment-hi.png
- phase6-evidence/phase6-after-ta.png
- phase6-evidence/phase6-before-ta.png
- phase6-evidence/phase6-search-en.png
- phase6-evidence/phase6-search-hi.png
- phase6-evidence/phase6-search-ta.png
- phase6-evidence/print-hi.png
- phase6-evidence/print-ta.png
- phase6-evidence/section19-reader-ta.png
