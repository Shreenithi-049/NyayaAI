# Citizen status

Current stage 11, partial acceptance. [Current results and blockers](CITIZEN_ACCEPTANCE.md) supersede the earlier baseline. See the final entry for open work. The numbered entries record development history.

## Change log

1. Audit in progress. SQLite read-only count 190 legal_documents, 1390 BGE-M3 rows covering 190 IDs. No database changes planned. Baseline in CITIZEN_TEST_RESULTS.md. Provider fallback can bypass inferred constraints. Comparison keys discard Indic marks. Next implement normalization.
2. query_intelligence.py preserves combining marks and canonicalizes decimal digits. Next validate document evidence.
3. module2.py excludes page separators from model evidence and checks span boundaries. OCR quality and model accuracy remain unmeasured. Next chat.
4. citizen_chat_service.py applies existing translation and visible failure notice to replies, mixed turns and cited prose. Next ranking.
5. hybrid_search.py applies inferred court/year before fallback and deduplicates local rows before slicing. Federated page size still depends on provider. Next repository.
6. RepositorySearch.jsx localizes excerpts, resets filters and rejects reversed ranges. Next advocate trust.
7. ecourts_service.py restricts profile/photo links to official HTTPS hosts and rejects ambiguous URLs. Third-party images suppressed. Next language switching.
8. useLocalizedOutput.js resets original mode on locale switch. Home and quick actions pending manual checks.
9. hybrid_search.py handles empty translation responses. Next regression and evaluation.
10. Baseline network-enabled run 126/127 passed. test_provider_identity.py patched an obsolete call. Corrected to mock hybrid provider. First regression 130/131 passed. Updated test_citizen_chat.py to mock translation and assert localized cited text. New citizen integrity and locale tests. Build passed, 44 UI tests passed. Health 200 and anonymous research 403. Local CPU NER and roles loaded. Next run final regression.
Local search smoke exposed wrong-statute matches. Added standalone English Act title constraint and fixed hidden active OPEN tab after repository searches. Retest next.
11. Partial acceptance. Final 133 backend and 44 frontend tests passed. Production build passed. See CITIZEN_TEST_RESULTS.md for per-feature results, dependencies and limitations. Modified files also include CitizenLegalRepositoryPage.jsx, evaluation/citizen*.py, tests/test_citizen_integrity.py, useLocalizedOutput.test.jsx and sample JSON reports. No schema or user data changes. Next reproduce Tamil OCR errors on independent scans, evaluate page quality and test recovery before changing OCR selection. Then run the manual matrix and label a frozen relevance set. Requires local checkpoints, Chrome, Indian Kanoon, eCourts and Gemini access.
The sample scorer reproduced micro F1 79.70% and Tamil CER 5.26%, WER 66.67% on one sentence. Manual matrix EN/TA/HI 01–22 remains unrun. Archived temporary test output outside the working tree.
Continuation. Raw OCR substitutions reproduced before spacing reconstruction. Added deadline and duty evidence, latest ruling selection, document follow-ups and scoped guidance. Browser and model checks pending.
Confirmed raw eCourts side-specific string lists. Added separate court appearances, state filter preservation and case lookup. Added matched term evidence, earlier local ID exclusion, Tamil-only OCR retry, accessible six-tile navigation and admin-only repository deletion.
Live assistant confirmed Gemini planning and conditional quote-checked retrieval. A paid-budget check excluded the existing free-only provider, now corrected. Fixed OCR digital line breaks before dependent marks. First browser attempt caught deadline variable shadowing, corrected and rerunning.
Chrome isolated all-role walkthrough passed including all six citizen routes in three locales, reader and private scan on each role. English eCourts returned 21 court appearances. Native results had no ranked appearances. Added English metadata reranking. Added adjacent title phonetic alias matching with ambiguity rejection.
Found an Indic boundary defect inside Tamil compound words with combining marks. Normalizer now keeps intact words. Added multilingual body-heading recognition for private agreements, notices, petitions and affidavits.
Windows translation uses a subprocess. Added single-flight pipe locking and forwarded the compact search setting. Guarded evaluation script entry points to prevent recursive Windows worker execution.
Local named-document replay resolved ID 9 for all three scripts. Live Hindi follow-up succeeded after provider overload. Hindi eCourts now returned two unverified appearances. Tamil had no supporting match on its native page, so added one translated provider page when reranking fails.
Inspection of retrieved titles revealed a trailing judgment year bypass and weak statutory remedy matches. Added year parsing and a multi-term statutory evidence check. Replaying affected groups.
Shared the digital Indic cleanup with the actual in-memory private upload path. Added encrypted, empty, malformed and recovery fixtures. All five digital samples matched. Two scans still differ.
New malformed upload test reproduced an uncaught MuPDF format exception. Caught the installed native library error family for HTTP 422 and rerunning recovery plus full regression.
Backend final 142/142 passed in 21.494 seconds, including malformed PDF recovery and two-user API tests. Additional frontend same-name regression in progress.
Final UI 45/45 across 11 suites, production build successful. Matrix 7 pass, 3 fail, 56 blocked or incomplete. No user records or schema changed. Next obtain complete public Act coverage with permission, adjudicate the 24-query pool and collect annotated native documents. Check the updated browser result below.
Rebuilt browser replay logged all role and locale assertions and clean shutdown. PowerShell wrapper exit 1 remains unexplained, see citizen-browser.txt. Verify native exit independently on the next replay.
Resolved browser verification. Direct subprocess capture confirmed native exit 0 with all nine pass milestones and clean shutdown. See CITIZEN_ACCEPTANCE.md for outstanding work.

## C5 follow-up, 17 December 2026 | Find a Lawyer

This update supersedes earlier C5 coverage notes. The first 25 records were a local page size. The backend stopped on string-only advocate lists and the UI paginated only verified profiles. A ten-record ranking cutoff and mixed-profile suppression further reduced discovery. The old short-lived cache did not preserve an expanding search.

Search now uses eCourtsIndia v2 numbered pages and resolves geography to provider codes. The [provider guide](https://blogs.ecourtsindia.com/2026/05/18/how-to-use-ecourtsindia-api/) documents the plural filters. Live probes with singular state and stateCode returned unrelated states. Exact facet resolution avoids silently broadening unsupported locations.

Defaults in backend_fastapi/.env.example are 25 records per page, four pages per action, ten additional matches as a stopping target and 40 page attempts per session. Load More Advocates resumes the same user and criteria. Changing inputs invalidates the cursor. Page caching, request locks, case ID deduplication and cumulative extraction avoid repeat work. Rate limits pause requests and credit exhaustion stops retrieval. Overlapping pages count toward the request budget.

Cards distinguish court appearances, verified identities and verified contacts. An appearance supports only the recorded role. Distinct names are not a count of people. Separate appearances remain separate without reliable identity evidence. The UI reports actual retrieval and examination counts and distinguishes partial coverage from exhaustion.

Scan state expires after ten minutes and is process-local. Multiple workers need session affinity or shared storage. Large scans can be slow, especially during model startup. These changes do not establish profile availability, legal accuracy or native-language acceptance. See CITIZEN_TEST_RESULTS.md for measured coverage.


### C5 list presentation revision

The list now hides search statistics, query translations and scoring explanations. Coverage metadata remains available internally. The automatic target counts distinct displayed name groups plus verified profiles, so repeated appearances alone cannot fill a page. A name group is a display convenience only. Expand it for separate court links and the identity caveat. Search skips translation of hidden evidence and embeds only distinct passages that need semantic scoring.

