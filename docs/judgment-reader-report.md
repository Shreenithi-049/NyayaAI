# NyayaAI judgment reader verification

## What happened at /documents/9/read

I inspected the local SQLite database read-only. Row 9 is a legacy API record named ik_257876.json. It has a 348-character description, an HTML-highlighted title, no external_id column value, no judgment_text and no extracted_text. Its source URL contains canonical ID 257876. The data identifies the legacy format. It does not establish which historical loader ran or whether a full copy was ever downloaded elsewhere.

The old route only tried a provider fetch for an ik-prefixed URL. Numeric ID 9 returned the description. The two short sections were pagination of that excerpt. The browser did not truncate a complete judgment. The authorized free-only account worked despite a zero paid allowance. No token, budget, acquisition or retention setting was changed.

## Changes

- The reader checks authorization before resolving incomplete public records. It reuses the repository’s canonical ID resolver, looks for a complete stored copy and falls back to the existing provider document endpoint. It checks returned IDs, title overlap and year where available. Provider errors leave a labeled excerpt with a retry action, or an error when no local record exists. These checks cannot detect every upstream omission.
- Live full text uses the existing short-lived provider cache. Viewing does not import or index it. Transient examination and translation skip durable database caches. The PDF endpoint generates a transient copy in memory for previously excerpt-only provider rows. Existing local downloads, ingestion, OCR, auth, role gates, embeddings, weights and trained checkpoints remain in place.
- Long public judgments over 750,000 characters use Module 2 rules over the available text. The initial view shows a sample of sections and entities to keep browser rendering bounded. Contextual questions run against the whole body. This path does not run the trained classifiers on millions of characters, show the full evidence inventory or translate a full non-English source into an English analysis pivot. Private-upload limits remain unchanged.
- The reader supports section jumps and original-text search, previous/next, original, translated and parallel views. Metadata comes from available source fields. Names stay in the caption and original text. Missing party or bench metadata is not inferred. The provider’s own ellipsis in the case caption is preserved.
- Legacy search highlights and encoded HTML now become text. The cleaner recognizes complete tags and handles a malformed opening blockquote marker in the 1973 report. Display fields use plain React text. The original database rows are unchanged.
- Search, repository and professional tools link internally. Redundant provider labels and the external case button were removed. Repository headers distinguish local counts from live coverage. Source metadata, print provenance and repository statistics remain available.
- I checked the [official API terms](https://api.indiankanoon.org/terms/). Direct displays require the original, unresized logo above results. Integrated uses require prominent attribution. Mandatory attribution therefore remains visible, including on provider-backed source cards. I did not treat the provider as the author of court decisions.

## Checks

The production frontend compiled. The targeted run passed 62 backend tests for reader, hybrid search, query intelligence, Module 2 and translation, plus 22 frontend tests across six suites. Tests include rejection of mismatched documents, in-memory PDF output, private access control, translation without persistent writes, encoded highlights and reassembly of a synthetic long judgment.

I used installed headless Chrome with the production build. The harness supplied synthetic authenticated roles and forwarded reader, examination and translation requests to the actual Python handlers with read-only SQLite and the existing free-only provider connection. This tests the rendered reader and handlers, excluding real login, the deployed HTTP middleware and click-through from every individual search tool.

The final body of document 9 contains 2,485,136 characters after normalization. After removing whitespace and markup including the malformed blockquote marker, a separate comparison matched all 2,064,722 remaining characters against the live response in order. Chrome traversed all 602 sections and reached paragraph 2264. This verifies the text supplied by the API, without independently certifying completeness against a court original.

| Browser role | Checked routes and results |
| --- | --- |
| Lawyer | Document 9 opened in 4.67 s at the handler, with no visible title markup. Chrome traversed 602 sections and exercised Previous, Next, Original, Translated and Side by side. The Hindi worker produced real translated text on the final section. Record 10 showed an explicit excerpt and Retry during an injected outage. |
| Citizen | Document 9 opened from the temporary provider cache in 2.61 s. Local document 55, Aparna Bhat, returned 51,541 characters and 27 sections in 0.06 s. |
| Judicial | Document 9 opened in 3.24 s. The live route ik-400294 returned 212,329 characters across 50 sections in 0.92 s. |

These are individual handler timings, not total browser load times. Module 2 examination ran in 12.38 s. The final-decision question ran in 11.78 s and returned two candidates, including S2484990 with the remittal in the closing order. Review the original when passages include earlier decisions. The first Hindi translation batch took about 25 seconds to warm up. I checked a visible section, not translation of all 602 sections or the linguistic quality of every language. The transient PDF was tested on a fixture, not the complete 1973 report. No claim of full end-to-end dashboard coverage is made.

## Restart

Run these from the repository root in two PowerShell terminals. Stop any previous instance first.

~~~powershell
Set-Location .\backend_fastapi
.\venv\Scripts\Activate.ps1
python run_local.py
~~~

~~~powershell
Set-Location .\frontend
npm.cmd start
~~~

## Manual demonstration

1. Log in as a Lawyer. Open [document 9](http://localhost:3000/documents/9/read). Check the caption, court, date, citation and absence of a raw bold tag. Use the section input to jump to the last section and press Enter. Search for “remitted to the Constitution Bench”. Check Previous and Next.
2. Choose Translated or Side by side, select a language and let the visible section translate. For a long judgment, allow time for local CPU inference. Return to Original, choose Examine document and ask “What is the final decision?” Check the original source text.
3. As a Citizen, open Legal Repository and read a full local record such as [55](http://localhost:3000/documents/55/read). Try [legacy record 10](http://localhost:3000/documents/10/read) with the provider reachable, then check the error and retry states if connectivity fails.
4. As a Judge, use a judgment selection or precedent link and open the shared reader. Compare with [the live case](http://localhost:3000/documents/ik-400294/read). Check that the source attribution is visible without leaving NyayaAI.
5. Keep the backend online for the demonstration. An excerpt-only row requires a working authorized provider or a still-valid temporary cache. Restarting the server clears that cache.

## Recovery

The verified pre-edit ZIP is at `C:\Users\hp\AppData\Local\Temp\NyayaReader-20261216-055738.zip`. Extract to a separate folder to compare or restore individual files. This archive contains the affected source trees as they stood before this task, including earlier assistant edits. It excludes the database, credentials and weights. Windows may clear its temporary folder.

## Changed files

- `backend_fastapi/app/api/document_reader.py`
- `backend_fastapi/app/api/module2.py`
- `backend_fastapi/app/api/research.py`
- `backend_fastapi/app/services/cached_translation_service.py`
- `backend_fastapi/app/services/indian_kanoon_service.py`
- `backend_fastapi/app/services/legal_plaintext.py`
- `backend_fastapi/app/services/module2.py`
- `backend_fastapi/tests/test_document_reader.py`
- `backend_fastapi/tests/test_translation_reliability.py`
- `docs/judgment-reader-report.md`
- `frontend/src/api/axios.js`
- `frontend/src/components/DocumentIntelligence.jsx`
- `frontend/src/components/KanoonAttribution.jsx`
- `frontend/src/components/MultilingualDocumentReader.jsx`
- `frontend/src/components/RepositorySearch.jsx`
- `frontend/src/i18n/translations/en.json`
- `frontend/src/i18n/translations/hi.json`
- `frontend/src/i18n/translations/ta.json`
- `frontend/src/pages/CaseDetailPage.jsx`
- `frontend/src/pages/RepositoryPage.js`
- `frontend/src/pages/ResearchPage.jsx`
- `frontend/src/pages/citizen/CitizenAskQuestionPage.jsx`
- `frontend/src/pages/citizen/CitizenLegalRepositoryPage.jsx`
- `frontend/src/pages/citizen/CitizenLegalResearchPage.jsx`
- `frontend/src/pages/judge/JudicialIntelligencePages.jsx`
- `frontend/src/pages/lawyer/LawyerResearchShared.jsx`
- `frontend/src/services/api.js`
- `frontend/src/services/assistantDocument.js`
- `frontend/src/services/documentReaderService.js`
- `frontend/src/utils/documentReader.js`
- `frontend/src/utils/legalText.js`
- `frontend/src/utils/legalText.test.js`
