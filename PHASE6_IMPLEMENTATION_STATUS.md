# Phase 6 — Multilingual output integration

**Acceptance remains open.** See the [December 13 correction report](PHASE6_CORRECTION_REPORT.md) for the latest implementation, browser checks, repository policy and limitations. Earlier stage labels below describe the previous implementation.

| Stage | State | Exit criterion |
|---|---|---|
| 6.1 Architecture audit | Complete | Trace dynamic output, type labels, existing models, storage, and hardware |
| 6.2 Centralized translation | Implemented | Load pinned local checkpoints and verify genuine translation in all six directions |
| 6.3 Legal protection and cache | Complete | Verify exact references, cache reuse, invalidation, and authorization |
| 6.4 Search output | Complete | Translate results after ranking and verify language switching without retrieval |
| 6.5 Document reader | Complete | Verify original, translated, and side-by-side views, plus feasible PDF export |
| 6.6 Dashboard outputs | Complete | Verify Citizen, Lawyer, and Judge dynamic outputs and chat language behavior |
| 6.7 Performance | Complete | Report cold and warm latency, memory, batching, and cache performance |
| 6.8 Evaluation | Acceptance open | Run feature, authorization, and Phase 1–5 regression checks |

## Verified architecture

React uses [LanguageContext](frontend/src/context/LanguageContext.js) and [i18next](frontend/src/i18n/i18n.js) for the interface locale. [TransliterationBar](frontend/src/components/TransliterationBar.jsx) converts input through the transliteration path. It does not translate result prose. The inspected FastAPI services expose no centralized output translation provider or persistent translation cache.

| Surface | Dynamic content that can remain in the source language |
|---|---|
| [Citizen research](frontend/src/pages/citizen/CitizenLegalResearchPage.jsx) and [shared research](frontend/src/pages/ResearchPage.jsx) | Result titles, descriptions, summaries or ranking explanations, and raw type values |
| [Citizen library](frontend/src/pages/citizen/CitizenLegalRepositoryPage.jsx) and [shared repository](frontend/src/pages/RepositoryPage.js) | Stored document titles, descriptions and other document metadata |
| [Case detail](frontend/src/pages/CaseDetailPage.jsx) | Summary, facts, issues, arguments, reasoning, decision, judgment text and similar-case descriptions. The existing reader shows source text and has an original PDF download path. |
| [Citizen case analysis](frontend/src/pages/citizen/CitizenCaseAnalysisPage.jsx), [case research upload](frontend/src/pages/CaseResearchUploadPage.js), and [upload](frontend/src/pages/UploadPage.js) | Extracted analysis, summaries, recommendations and related cases where rendered |
| [Lawyer research tools](frontend/src/pages/lawyer/LawyerResearchShared.jsx) | Returned research, arguments, case briefs, citation context and report prose |
| [Judicial intelligence](frontend/src/pages/judge/JudicialIntelligencePages.jsx) and [shared comparison](frontend/src/pages/JudgmentComparisonPage.jsx) | Comparison, precedent, reasoning and synthesis text, plus API-originated labels |
| [Lawyer discovery](frontend/src/pages/citizen/FindLawyerPage.jsx) and [Citizen drafts](frontend/src/pages/citizen/LegalDraftGeneratorPage.jsx) | External case and profile metadata and generated draft text. Names and identifiers should remain as supplied. |
| [Citizen chat](frontend/src/pages/citizen/CitizenAskQuestionPage.jsx) | Phase 5 already generates replies in the chosen or detected language. Source metadata and passages retain their source language. Keep generated replies and explicit language preferences intact. |

The shared [research client](frontend/src/services/researchService.js) sends Citizen and shared research queries to [unified research search](backend_fastapi/app/api/research.py). That route uses legacy MiniLM and Indian Kanoon. It accepts language metadata but does not use it to switch embedding pipelines. The separate [multilingual search API](backend_fastapi/app/api/multilingual_search.py) uses [BGE-M3](backend_fastapi/app/services/multilingual_search_service.py) and `multilingual_index`. Phase 5 uses that separate retriever through [citizen_chat_service.py](backend_fastapi/app/services/citizen_chat_service.py). Translation should consume ranked results without changing either retriever. This was the audit finding. Stage 6.4 now routes Tamil- and Hindi-script queries from the two main research pages to the existing Phase 3 endpoint. Latin-script queries continue to use the legacy endpoint.

SQLite models include [LegalDocument](backend_fastapi/app/models/legal_document.py), the [multilingual index](backend_fastapi/app/models/multilingual_index.py), and separate cached [judicial](backend_fastapi/app/models/analysis_result.py) and [lawyer](backend_fastapi/app/models/lawyer_analysis_result.py) analysis results. The new translation cache should use its own additive migration. The [document API](backend_fastapi/app/api/documents.py) has legacy list/detail routes without a user dependency. Do not treat visibility through those routes as permission to translate private uploaded documents. Enforce source authorization on translated text, cached responses and exports.

### Classification defect

A read-only immutable SQLite snapshot confirmed seven sampled statutory rows stored with category `JUDGMENT` and a null refined type. Examples include *Article 21 in Constitution of India*, *Article 14 in Constitution of India*, and *Section 13 in The Hindu Marriage Act, 1955*. The immutable snapshot does not include any uncheckpointed WAL changes. The [research result mapper and case creation paths](backend_fastapi/app/api/research.py) and [Indian Kanoon ingestion](backend_fastapi/app/services/ik_ingestion_service.py) assign judgment unconditionally. Citizen research displays the returned category directly. Phase 4 has a [separate refined classifier](backend_fastapi/app/services/multilingual_classification_service.py), so it does not correct legacy search labels automatically. Establish a shared display-type resolver that favors reliable metadata and clear statutory headings, preserves court decisions citing those provisions as judgments, and gives ambiguous material an unknown label. Test statutory provisions, court orders, FIRs, petitions and contracts before any persisted correction. No records were modified.

## Model evaluation and local inference

| Pair | Initial checkpoint |
|---|---|
| English → Tamil or Hindi | [En–Indic distilled 200M](https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M) |
| Tamil or Hindi → English | [Indic–En distilled 200M](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M) |
| Tamil ↔ Hindi | [Indic–Indic distilled 320M](https://huggingface.co/ai4bharat/indictrans2-indic-indic-dist-320M) |

The distilled variants are the initial CPU candidates. The host has an Intel i7-8665U, 15.81 GiB physical RAM with 3.43 GiB available during the probe, and about 6.5 GiB of free workspace disk. The project venv uses PyTorch 2.14.1+cpu and Transformers 4.57.6. CUDA is unavailable in that venv. BGE-M3 and MiniLM are cached. IndicTrans2 weights, IndicTransToolkit, and SentencePiece were absent at the initial audit.

The local Hugging Face client reports no credential. Access probes for each official checkpoint's `config.json` returned `GatedRepoError`, HTTP `401`. Those probes established the original access blocker. Because the existing embedding stack already uses memory and model code runs in-process, start with one lazy CPU model resident at a time and bounded concurrent inference. The model cards use custom model code. Review and pin the exact model revision before enabling it.

For a fresh environment, accept the checkpoint access terms in a Hugging Face account and authenticate the local Hugging Face client with a read token before downloading weights. Keep the token out of chat, tracked files and command output. Rerun the checkpoint probes before installing or loading the models. An alternate locally runnable model would require evaluating all six language directions and legal reference fidelity before selection.

Access was rechecked after the request to proceed. The local Hugging Face client still had no credential, and all three checkpoint configuration requests again returned HTTP `401` (`GatedRepoError`). Stage 6.2 remained blocked during that check.

After local login, Hugging Face accepted the token at its identity endpoint. All three checkpoint configuration requests returned HTTP `403` (`GatedRepoError`), and the English-to-Indic repository reported that the authenticated account is not on its authorized list. Repository access was blocked at that point. No weights were downloaded during that attempt.

## Stage 6.2 implementation and verification

After repository access was granted, all three configuration probes succeeded. The authorized snapshots were downloaded to the Hugging Face cache, including one safetensors file per checkpoint, configuration, tokenizer data, and pinned model code. The weight files total 3,295,315,616 bytes (about 3.07 GiB).

| Checkpoint | Revision | CPU model and tokenizer load | Two-sentence inference batches |
|---|---|---:|---|
| En–Indic distilled | `2cfd0a20057756d756bf3e53528f492afc52f91a` | 3.21 s | EN → TA 5.01 s, EN → HI 3.21 s |
| Indic–En distilled | `d66a2122ad6d28184f3dc3797b652bd80ae3f65f` | 2.11 s | TA → EN 4.35 s, HI → EN 2.68 s |
| Indic–Indic distilled | `ffb7582b6d43791f1fb26b2153fc065f2e9ea575` | 2.57 s | TA → HI 6.85 s, HI → TA 4.95 s |

The offline checkpoint smoke tests passed in all six directions with two synthetic sentences per direction. A test checked output count, target script and distinct, nonempty translations. The times are individual observations using four CPU threads, including preprocessing and postprocessing for each inference batch. They are not throughput, percentile, or translation quality benchmarks. Windows built IndicTransToolkit 1.1.1 from source for Python 3.10. The initial isolated model probe used SentencePiece 0.2.3 and indic-nlp-library 0.92. The configured backend environment now has IndicTransToolkit 1.1.1, SentencePiece 0.2.3 and the toolkit's declared indic-nlp-library-itt 0.1.1 dependency. Installation used constraints to preserve previously installed versions.

The service loads a pinned local snapshot on demand, reuses the active model family, and serializes inference within a backend process. It accepts an explicit source language or uses the existing script-based detector. It keeps newline breaks across segmented text, bounds request size and model batches, and returns an error when translation is unavailable. It supports CPU and CUDA configuration. Only CPU was exercised. No text was sent to an external translation service.

### Translation API

Use `POST /api/translation` with the existing bearer authentication. Submit one text or a batch of up to 16 texts, 4,000 characters per text and 12,000 characters per batch.

```json
{
  "texts": ["The court heard both parties.", "The library opens in the morning."],
  "source_language": "en",
  "target_language": "ta"
}
```

Responses contain `translations` in input order and the requested `target_language`. Source accepts `auto`, `en`, `ta`, or `hi`. Target accepts `en`, `ta`, or `hi`. Invalid input returns `422` and busy or unavailable inference returns `503`. Identical source and target languages return the supplied text. The endpoint translates submitted text and does not read documents by ID.

Install [the optional runtime dependencies](backend_fastapi/requirements-translation.txt) in the backend environment. The pinned snapshots are used automatically when present in that environment's Hugging Face cache. The optional `TRANSLATION_*_DIR` variables point to trusted local checkpoint directories, and `TRANSLATION_DEVICE` selects `auto`, `cpu`, or `cuda`. After restarting FastAPI, the endpoint is listed in `/docs`.

## Stage 6.3 — Legal references and persistent cache

Recognized dates, citations, statutory identifiers, case numbers, URLs and labeled names are copied verbatim. The request can supply exact protected names and other official strings from trusted document metadata. Protected spans bypass inference and are reassembled in order, including when they overlap. This choice guarantees fidelity for recognized spans but may affect grammar around them. Unrecognized citation formats and names require metadata or additional rules and evaluation.

The configurable glossary has English, Tamil and Hindi entries and an effective version derived from its declared version and contents. Set `TRANSLATION_GLOSSARY_PATH` to a trusted UTF-8 JSON file such as:

```json
{
  "version": "1",
  "entries": [
    {"en": "burden of proof", "ta": "நிரூபிக்கும் பொறுப்பு", "hi": "प्रमाण का भार"}
  ]
}
```

Authenticated `POST /api/translation` retains the Stage 6.2 request and response fields and accepts optional `protected_terms`. For example, `["Rao v. Singh", "Anita Devi"]` preserves those strings wherever they occur. A display title can be requested as another input while the caller retains its original title. The API takes submitted text only and has no document-ID lookup, export, or cross-user cache access.

The cache stores language pair, original text hash, model identity and revision, glossary version, translation and UTC timestamp. The lookup key also includes the account, installed translation library versions, protected terms and processing version. Changing those inputs produces a fresh cache key. Old rows remain stored until a future retention policy removes them. Identical items are deduplicated within each request, concurrent misses are serialized within one backend process, and the database primary key prevents duplicate rows. Separate worker processes can still compute the same miss before one writes it. The cache persists user-supplied translated text, scoped to the requesting account.

A SQLite online backup was created and passed `PRAGMA quick_check` before migration. It is named `nyayaai-before-phase6-3-20261212-095533.db` in the Windows temporary directory. The additive migration `20261212_01` passed on a disposable copy and on the workspace database. Both retained 129 document rows. The workspace cache was empty immediately after migration. The four existing Alembic prerequisites were made visible to Git so a future checkout can include the full chain.

### Stage 6.3 verification

- Passed 19 automated tests including six legal protection and cache tests, four translation tests and nine chat regression tests.
- An offline CPU run preserved the synthetic case title, statutory subsection and date in Tamil output. Closing and reopening the disposable SQLite database returned the exact cached translation. One observed cold request took 18.744 s and the subsequent persistent cache hit took 15.9 ms.
- This stage does not establish legal translation adequacy, coverage of every reference pattern, or dashboard integration. Those remain pending.

### Stage 6.3 file inventory

- Added `backend_fastapi/app/services/legal_translation.py`, `backend_fastapi/app/services/cached_translation_service.py`, `backend_fastapi/app/models/translation_cache.py`, `backend_fastapi/alembic/versions/20261212_01_add_translation_cache.py`, and `backend_fastapi/tests/test_legal_translation.py`.
- Updated `backend_fastapi/app/api/translation.py`, `backend_fastapi/app/services/translation_service.py`, `backend_fastapi/app/core/config.py`, `backend_fastapi/alembic/env.py`, `backend_fastapi/.env.example`, `backend_fastapi/.gitignore`, `backend_fastapi/tests/test_translation.py`, and this tracker.
- The existing migration files newly visible to Git are `20260823_01_add_multilingual_embedding.py`, `20260824_01_create_multilingual_index.py`, `20250115_01_add_extraction_metadata_and_processing_jobs.py`, and `20261211_01_add_phase4_ner_classification_metadata.py` under `backend_fastapi/alembic/versions/`.

## Stage 6.4 — Multilingual search output

- Citizen Legal Research and shared Research send Tamil and Hindi script queries to existing BGE-M3 retrieval, and Latin-script queries to existing MiniLM retrieval. The decision follows the submitted text, including accepted transliteration, independently of the interface language. Ranking, scores, and identifiers are preserved from the selected search endpoint. The judgment comparison selector keeps its existing retrieval and now offers translated display titles.
- The result lists request translation after retrieval. Titles, description or matched snippet, available summaries, and applicable recommendation or match explanation are processed by the local translation API. Original titles and official metadata remain available. Translated previews of long result prose are clipped at approximately 500 characters. Full text translation is reserved for the reader.
- The Original and Translated controls change presentation without running retrieval again. Requests are serialized across search widgets, deduplicated within each widget, and keyed by language and exact field inputs. Delayed responses for obsolete selections cannot update the current display. Failures retain the source fields and display a localized notice.
- Search responses carry a separate `display_document_type` field. Clear statutory provisions, acts, FIRs, petitions, contracts, and court decisions receive distinct labels. Ambiguous legacy results can display as unclassified. The field also drives the case detail heading badge. Persisted categories, original documents, and the ranking algorithms were preserved.
- The existing BGE-M3 response supplies matched excerpts and metadata. Richer summaries and legacy decision-support prose are translated where available in the MiniLM/Indian Kanoon response. Document reader, repository, and specialized dashboard analysis output are addressed in later stages.

### Stage 6.4 verification

- The seven stored provisions sampled in the audit all resolved to `statutory_provision` in a read-only check.
- All 22 targeted backend tests passed, including classification, translation, cache, and chat tests. All 23 Phase 3 multilingual retrieval checks passed, including Tamil-to-English and Hindi-to-English retrieval.
- All nine targeted frontend tests passed. The search tests covered English and multilingual endpoint selection, preserved order and IDs, locale switching after results arrived, ignored stale replies, original view, and translation failure fallback.

- An offline display-field smoke test produced Tamil and Hindi text while preserving the exact `Article 21` identifier. The Tamil batch took 23.46 s on the cold path and the following Hindi batch took 3.32 s. A browser session against the full running app was not exercised.
- The React production build succeeded with existing unused-variable warnings.

### Stage 6.4 file inventory

- Added `backend_fastapi/app/services/document_display_type.py`, `backend_fastapi/tests/test_document_display_type.py`, `frontend/src/hooks/useSearchResultTranslation.js`, `frontend/src/components/SearchTranslationControls.jsx`, `frontend/src/utils/resultLanguage.js`, `frontend/src/services/researchService.test.js`, and `frontend/src/pages/citizen/CitizenLegalResearchPage.test.jsx`.
- Updated `backend_fastapi/app/api/research.py`, `app/schemas/multilingual_search.py`, `app/services/multilingual_search_service.py`, and `app/services/semantic_search_service.py` under the backend, plus `frontend/src/services/researchService.js`, `frontend/src/pages/ResearchPage.jsx`, `frontend/src/pages/CaseDetailPage.jsx`, `frontend/src/pages/JudgmentComparisonPage.jsx`, and `frontend/src/pages/citizen/CitizenLegalResearchPage.jsx`, all three frontend translation JSON files, and this tracker.

### Manual search checks

Sign in as a Citizen and submit an English query. Switch the interface to Tamil and Hindi while the list remains open. Confirm that the query, ordering, official titles and citations remain stable as translated text appears. Switch quickly between both languages, then use Original and verify the source text returns without another retrieval. Submit Tamil and Hindi queries and verify that English source material can appear and be rendered in the selected language. Search for Article 21 and check the statutory-provision label in the list and case detail.

## Stage 6.5 — Multilingual document reader

- The reader is available in case details and from both legal libraries. It offers Original, Translated and Side by side views, with a language selector that defaults to the website language.
- No translation runs until the user requests the visible section or the full text. Translation proceeds in bounded, reference-aware segments, reports progress, and can stop between segments. A failed or stopped run preserves completed segments and can resume. Changing the language drops obsolete replies. Reader pagination is separate from source page numbering.
- The reader retains source headings, paragraph numbers, form-feed page boundaries where present, recognized legal references, and source metadata. It identifies an excerpt if full text is unavailable. Documents without stored page boundaries have no inferred source page numbers.
- Authenticated `GET /api/documents/{document_id}/reader` is a read-only source endpoint. It allows the owner or an administrator for private uploads, and signed-in users for recognized public sources. Other accounts receive a generic `404`. The reader uses the existing local, account-scoped translation API. Legacy case and download routes retain their original behavior.
- Original PDF access remains available, including from the standalone reader when a stored PDF exists. **Save translated PDF** opens a browser print view once all segments are ready. Select **Save as PDF** in the print dialog. The export uses a separate document with an unofficial translation notice, original title and citation, source reference, and translated paragraphs. It does not write files on the server.

### Stage 6.5 verification

- Passed 23 targeted backend tests, including unauthenticated and cross-account private-document denial, owner access, and source metadata preservation.
- Passed 13 targeted frontend tests across the reader, search and chat. The reader tests cover on-demand translation, side-by-side display, reference-aware segmentation, stale-language replies, resuming after an error, and print escaping.
- A disposable FastAPI test obtained a private synthetic document as its owner and ran real local Tamil inference on two source passages. It preserved `Section 12(3)(a)`. The single observed CPU run took 19.29 s.
- Headless Chrome on Windows generated Tamil and Hindi PDF samples from the print template. Visual raster inspection confirmed rendered scripts. PyMuPDF extracted both scripts and the exact source citation and subsection. Both PDFs embedded Nirmala UI fonts. Font availability and shaping on other platforms have not been verified.
- The production frontend build succeeded. Long-document translation remains incremental, and performance tuning and broader browser coverage are pending.

### Stage 6.5 file inventory

- Added `backend_fastapi/app/api/document_reader.py`, `backend_fastapi/tests/test_document_reader.py`, `frontend/src/pages/DocumentReaderPage.jsx`, `frontend/src/components/MultilingualDocumentReader.jsx`, `frontend/src/components/MultilingualDocumentReader.test.jsx`, `frontend/src/services/documentReaderService.js`, and `frontend/src/utils/documentReader.js`.
- Updated `backend_fastapi/app/main.py` and `backend_fastapi/app/services/legal_translation.py`. Updated frontend routing, both repository pages, case details, the shared search translation queue and its test mock, and the three locale dictionaries. No database migration was needed for this stage.

### Manual reader check

Open **Read document** from a library or expand **Document reader** in Case Detail. Confirm the original text and original PDF. Select **Side by side** and translate the current section in Tamil, then Hindi. Compare citations and paragraph numbers against the original. Start a full translation, stop after one segment, and resume. After completion use **Save translated PDF**, choose **Save as PDF**, and verify the script renders and can be searched.

## Stage 6.6 — Dashboard-wide multilingual output

- Citizen case analysis translates the uploaded document summary and related-case descriptions. The view now reads the upload API's `uploaded_document` payload, including its generated summary. Drafts offer a translated preview. The original draft remains the source for edits and PDF downloads.
- Lawyer advanced research, argument analysis, citation discovery and case similarity use the same presentation layer for explanations, analysis, relevant passages and report prose. Official source identifiers and statutory lists remain as supplied.
- Judge judgment comparison, precedent analysis, reasoning flow and case-law synthesis translate dynamic report text. Shared judgment comparison also translates the compared passages. Precedent relationship labels use explicit English, Tamil and Hindi translations. Numeric scores and comparisons are computed by existing services.
- Case detail and case-research upload now localize displayed summaries, extracted facts, reasoning, guidance and related-case explanations where supplied. Both library views translate document previews as cards enter the viewport. Repository and upload display labels use the shared document-type resolver.
- Lawyer discovery translates available profile descriptions, practice areas and explanatory case metadata. Locale changes do not refetch an open profile or case. Names, account contact details, court names, citations and case IDs retain their original values.
- Translated views use the local account-scoped translation cache and preserve the source response separately. Original content is available immediately and remains visible if translation fails. Existing Phase 5 chat continues to generate multilingual responses and respects explicit language selection without a second translation pass.

### Stage 6.6 verification

- Passed 23 frontend tests, including mounted Citizen case analysis, Lawyer research, and Judge synthesis fixtures. Tests cover target-language output, official references, original toggles, locale races, same-language text, edit mode, and service failures.
- Passed 23 targeted backend tests and all six Phase 4 regression groups. The Phase 4 suite exercised mocked OCR failure handling. Live Tesseract support was unavailable in the test environment.
- The production frontend build succeeded with the existing unused-variable warnings. An immutable SQLite smoke check confirmed that the repository serializer displays Article 21 as a statutory provision while preserving its stored ID and title.
- Dashboard tests used deterministic report and translation fixtures. Full browser sessions with live role accounts, live eCourtsIndia profile data, and long-report performance are pending.

### Stage 6.6 file inventory

- Added `frontend/src/components/OutputLanguageControl.jsx`, `frontend/src/components/RepositoryDescription.jsx`, `frontend/src/config/outputProse.js`, `frontend/src/hooks/useLocalizedOutput.js`, `frontend/src/hooks/useLocalizedOutput.test.jsx`, and `frontend/src/pages/DashboardOutput.test.jsx`.
- Updated `frontend/src/utils/documentReader.js`, `frontend/src/components/SearchTranslationControls.jsx`, the three locale dictionaries, `frontend/src/pages/CaseDetailPage.jsx`, `CaseResearchUploadPage.js`, `JudgmentComparisonPage.jsx`, `RepositoryPage.js`, the Citizen case analysis, repository, lawyer discovery and draft pages, `lawyer/LawyerResearchShared.jsx` and `judge/JudicialIntelligencePages.jsx`. The backend serialization changes are in `backend_fastapi/app/api/documents.py`, `backend_fastapi/app/services/document_service.py`, and `backend_fastapi/app/services/semantic_search_service.py`. No schema migration was needed.

### Manual dashboard checks

Open one report in each role and change the interface language between English, Tamil and Hindi. Verify report prose updates without rerunning the analysis, and check names, dates, case IDs, courts and citations in Original view. In Citizen drafts, edit and download the original after viewing its translation. In lawyer discovery, use an available profile with an About description, switch languages, and verify the contact and case links remain stable. Ask a Citizen Chat follow-up with an explicit answer language different from the site language.

## Stage 6.7 — Performance and reliability

- IndicTrans2 translation groups similarly sized sentences, avoids decoding exact repeats more than once within a request, and reassembles output in source order. The pinned checkpoints use their tuple-based decoder cache on the tested Transformers 4.57.6 runtime. The default dynamic cache failed on this checkpoint. Custom model directories and other Transformers versions use decoding without the cache. Earlier translation rows are retained, while the updated pipeline uses a new cache key version.
- Each backend process runs one translation worker. Identical in-flight account-scoped batches share a result. Queued batches recheck the persistent cache before inference, and cache hits bypass the worker. `TRANSLATION_MAX_PENDING` defaults to four distinct jobs including the running job. A full queue returns HTTP `503`.
- `TRANSLATION_TIMEOUT_SECONDS` defaults to 75 seconds, including queue time. A deadline exceeded before or during translation returns HTTP `504`. The decoder checks the deadline between steps. The cache writes a complete batch after successful inference. User-facing views retain their source text on errors. The reader submits up to three segments at once and can resume after each completed group.
- Diagnostics report the target locale, hit and miss counts, and elapsed time. The service uses local checkpoint weights and keeps one model family resident. Corpus-wide pretranslation was not run.

### Measurements

Run `python scripts/benchmark_translation.py` from `backend_fastapi` with the three cached models. The benchmark uses synthetic text, a disposable SQLite database and four CPU threads. These are single observations on the Windows development host. The peak figures are for the benchmark process, rather than the full app or a GPU deployment.

| Measurement | Observed |
|---|---:|
| Same two-item decoder-only test, without cache | 17.69 s |
| Same two-item decoder-only test, with legacy cache | 3.25 s, identical token IDs |
| Cold English-to-Tamil translation, two short inputs | 25.474 s |
| Warm English-to-Tamil repeated-paragraph fixture | 1.478 s |
| Persistent SQLite cache hit for the repeated fixture | 6 ms |
| Peak working set before inference | 213.5 MiB |
| Peak working set after all three model families | 1,300.6 MiB |

The earlier Stage 6.2 HTTP smoke test observed 82.49 s for the repeated-paragraph fixture. The new measurement runs through the service rather than FastAPI, and repetition makes this fixture especially favorable to deduplication. Full-document latency and production throughput cannot be inferred from it. Cold model initialization remains noticeable.

All six translation directions produced text in the requested script and preserved `Section 12(3)(a)` in offline tests. The observed times for the single reference fixture were EN→TA 1.360 s, EN→HI 1.517 s, TA→EN 5.172 s, HI→EN 1.224 s, TA→HI 7.777 s, and HI→TA 1.361 s. The first use of each model family includes its load time. CUDA, multiple backend workers under concurrent load, and translation quality on real legal corpora remain unverified.

### Verification and files

- Passed 27 backend tests, including queue capacity, coalescing, timeouts, expired queued work, and sentence boundaries. Passed 23 frontend tests including failed-batch resume and stale-language handling. The React production build succeeded with existing unused-variable warnings.
- Added `backend_fastapi/scripts/benchmark_translation.py` and `backend_fastapi/tests/test_translation_reliability.py`. Updated translation configuration, endpoint and services, their tests, the reader batch logic and its tests, and this tracker. No schema or retrieval changes were required.

## Stage 6.8 — Testing and evaluation

The initial evaluation on 13 December 2026 found that retrieval and translation did not run reliably in the same Windows process. The incident follow-up below records the fix and smoke test. Testing used synthetic text, disposable SQLite databases, and cached model weights. Gemini received only the synthetic conversations and fictional evidence described below.

| Scenario | Observed result |
|---|---|
| 1. English search and English display | Passed in the mounted research page with a fixture. The Phase 4 integration runner separately passed the MiniLM English HTTP search. |
| 2. Tamil query, English judgment, Tamil display | BGE-M3 retrieved the English judgment at rank 2 of 2. A separate IndicTrans2 process translated the retrieved passage into Tamil and preserved its citation. The frontend service test verified the Tamil route. |
| 3. Hindi query, English judgment, Hindi display | BGE-M3 retrieved the English judgment at rank 1 of 2. A separate IndicTrans2 process translated the retrieved passage into Hindi and preserved its citation. The frontend service test verified the Hindi route. |
| 4. English search and Tamil display | The mounted page requested Tamil for existing English results. In the separate-process check an English BGE-M3 query found the expected judgment at rank 1 of 2 and reused the Tamil translation. The production frontend's English MiniLM route passed separate checks. |
| 5. Language switch with results open | Passed with frontend fixtures. The original view, citations, query, result order and case navigation were preserved. |
| 6. Rapid language switches | Passed with delayed frontend fixtures. The last locale won and retrieval ran once. |
| 7. Original and translated documents | Mounted reader verified original download access, on-demand translation and side-by-side output. Stage 6.5 independently verified real inference on two owner-accessible passages. |
| 8. Long judgment translation | Reader fixtures covered batching, retaining completed passages and resuming after failure. The offline benchmark covered a repeated-paragraph input. Real IndicTrans2 translated six distinct synthetic judgment passages in two batches, with the citation preserved in every passage. Warm CPU time was 7.159 s for Tamil and 6.636 s for Hindi. Full-length real judgments remain unverified. |
| 9. Citations and statutes | Legal-span tests passed, and exact `Section 12(3)(a)` survived real inference in all six directions. |
| 10. Cache reuse | Cache scope, repeat and invalidation tests passed. The offline benchmark verified a persistent hit. |
| 11. Translation failure | Frontend tests preserved source content and resumed partial progress. Backend tests covered busy, deadline and no cache write on failed inference. |
| 12. Document classification | Classification tests passed for the supported types, including a Hindi legal notice uploaded with an incompatible user-selected category. |
| 13. Tamil and Hindi PDFs | Headless Chrome on Windows rerendered both synthetic reader print fixtures. PyMuPDF found raster ink, searchable target-script text and the exact citation. |
| 14. Chat conversation and language | Live Gemini answered a history-dependent general follow-up in English, Tamil and Hindi. With a mocked evidence retrieval returning one fictional passage, Gemini cited that passage and gave the expected explanation. Frontend and backend chat regressions also passed. |
| 15. Unauthorized access | Reader tests denied anonymous and cross-account access to private text. Cache scoping and translation authentication tests passed. A disposable app run exercised registration, captured OTP, login, Bearer authentication and denial of Citizen access to an admin-only edit. |

### Regression and performance

- Passed 27 backend unit tests and 23 frontend tests. The strict React production build passed after removing three unused bindings in `frontend/src/App.js`, `frontend/src/pages/CaseDetailPage.jsx`, and `frontend/src/pages/RepositoryPage.js`.
- Passed all 23 BGE-M3 standalone retrieval checks and all six Phase 4 groups. The Phase 4 runner passed with PyTorch intra-op and inter-op threads each set to one after a native Windows access violation in a prior run. It covered uploads, extraction, simulated OCR failures, NER, classification, permissions, BGE-M3 indexing and legacy MiniLM search. The registration smoke check captured email delivery in a test double.
- All six local IndicTrans2 directions passed the repeat benchmark. Cold English-to-Tamil took 18.866 s, the warm repeated fixture took 1.250 s, and the persistent hit took 3 ms. Peak process working set was 1,303.4 MiB. These observations are from the isolated translation benchmark.
- Combined checks exposed native Windows failures in PyTorch and Transformers. One combined attempt returned a checkpoint-load error, and a retry stopped the process with an access violation during weight loading. A diagnostic buffered-load attempt stopped in BGE-M3 embedding before reaching the translation loader. The cause remains unconfirmed. Production model loading and retrieval were left intact.
- The two-document lease fixture also exposed a ranking miss. The Tamil query returned the relevant judgment second behind a road-permit fixture in one isolated run. Passing the relevant passages from BGE-M3 to IndicTrans2 in separate processes succeeded for all three queries and verified cached replay. The fixture is too small to estimate corpus-wide retrieval quality.

### Remaining acceptance work

1. Recheck the full multilingual search and display flows in a browser on the deployed Windows backend. The Windows runtime now keeps translation in a separate local process.
2. Exercise all Citizen, Lawyer and Judge features with real role sessions, a multi-page public judgment, and the original and translated PDF actions.
3. Run live OCR with installed Tesseract language packs. Test PDF shaping and search on the supported browser and OS combinations.
4. Evaluate chrF++ and BLEU once suitable aligned legal references are available. Human-reviewed adequacy, legal terminology accuracy, corpus-level retrieval quality, and broader answer grounding need labeled or reviewed material. No such metrics were reported from these fixtures.

### Windows search and translation incident

The user reported HTTP 500 from multilingual search, HTTP 503 from translation, and case detail waiting without a response. Development smoke tests reproduced a native IndicTrans2 fault during memory-mapped weight loading. Reading the entire checkpoint through a buffer also exhausted memory while BGE-M3 was active.

- Windows now runs translation in a restartable local process. It reads the pinned IndicTrans2 weights one tensor at a time and keeps the original generation settings. The existing queue and cache stay in the API process.
- Multilingual search streams vectors and IDs and fetches judgment details only for ranked hits. BGE-M3 load and encode are serialized, with one PyTorch CPU thread on Windows.
- Browser searches fail through the existing error view after 45 seconds. Case detail uses a 30-second timeout and cancels obsolete requests when the selected case changes.
- On disposable data, one Windows backend returned Tamil search and case detail while a cold Tamil translation was underway. All three requests succeeded within 34.7 seconds total. Warm Hindi translation succeeded, and another Tamil request succeeded after the worker was deliberately terminated. Live browser role sessions and a full-length public judgment remain open.

### Live Windows startup and Tanglish search follow-up

The browser preflight and health route initially timed out. A fresh Uvicorn run reproduced `WinError 10014` in Windows Proactor socket acceptance. The local launcher `backend_fastapi/run_local.py` selects the Windows Selector loop and binds to loopback. Dataset imports and recovery now run after the database schema is ready without holding up HTTP startup.

Both research pages wait for the editable transliteration preview to be accepted or dismissed before sending search. Edits cancel the previous conversion and the conversion request has a 15-second client timeout. On the live backend, health returned in 86 ms and browser preflight in 6 ms. The first Tamil conversion took 11.618 s, and the first Tamil retrieval took 14.029 s including model load. A warm search for `குடும்ப வன்முறை` took 1.785 s. The top three results were sections 18, 19 and 20 of the Protection of Women from Domestic Violence Act, 2005. The first conversion suggested `குடும்பா வன்முறை`, and that spelling ranked a different topic first. The preview lets the user correct it before retrieval.

## Sequential implementation plan

1. Completed Stage 6.2. Loaded the three distilled models in isolated local inference runs, tested all six directions, and implemented a bounded single/batch API with segmentation, lazy loading and CPU/CUDA selection.
2. Completed Stage 6.3. Protected spans bypass inference, the glossary and source hashes version cache entries, and authentication scopes cache access. The additive migration was backed up and verified.
3. Implemented Stage 6.4. Search result presentation, locale switching, fallback, and type resolution are wired and covered by the checks above.
4. Completed Stage 6.5. Added paragraph-level reading, progress, original download and a translated browser PDF export. Verified Tamil and Devanagari rendering and searchable text on Windows.
5. Implemented Stage 6.6. Dashboard outputs reuse the local translation presentation layer. Phase 5 chat keeps its own generation and language controls.
6. Completed Stage 6.7. Profiled cold and warm translation and cache hits, measured peak working set, optimized decoding and batching, and bounded queued work and deadlines.
7. Evaluated the 15 scenarios at the levels recorded in Stage 6.8. Combined-model runtime reliability, live role coverage and labeled quality evaluation remain open.

## Actual checks and file changes

- Completed static source and dependency inspection, hardware and cache checks, and three gated checkpoint probes.
- Verified the classification defect from an immutable database snapshot. The audit and Stage 6.2 made no schema or database changes. Stage 6.3 applied the additive cache migration above.
- Ran all six offline inference smoke tests and 13 unit and API tests (four translation tests and nine Phase 5 chat regression tests). All passed.
- An isolated FastAPI route using real offline inference and the installed backend dependencies returned HTTP `200` for a cold two-sentence batch (22.55 s), a warm two-sentence batch (2.91 s), and a longer segmented request (82.49 s). The segmented result retained the blank line separating paragraphs. These are individual CPU observations, and the longer request exposes a latency issue to address before dashboard rollout. Later testing and remaining acceptance items are recorded in Stages 6.5, 6.7 and 6.8.
- Created `PHASE6_IMPLEMENTATION_STATUS.md`, `backend_fastapi/app/api/translation.py`, `backend_fastapi/app/services/translation_service.py`, `backend_fastapi/requirements-translation.txt`, and `backend_fastapi/tests/test_translation.py`.
- Modified `backend_fastapi/app/core/config.py`, `backend_fastapi/app/main.py`, and `backend_fastapi/.env.example`. The database and embedding pipelines were preserved. Stage 6.3 verification and its file inventory are recorded above.

## Manual acceptance checks

Search in English, Tamil and Hindi. With results still open, switch between Tamil and Hindi rapidly and verify that the query, ranking, IDs and selection remain stable while the display follows the final locale. Compare source and translated passages, open an original PDF and any available translated export, check dates and statutory references character for character, and repeat a translation to verify a cache hit. Use a second account to verify that a private document translation and its export cannot be fetched across accounts. Ask a follow-up in Citizen Chat with an explicit language selection and verify that translation does not override it.
