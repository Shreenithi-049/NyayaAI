# Citizen test results

See [continuation results](CITIZEN_ACCEPTANCE.md) for current validation. Earlier figures below are the original baseline.

Baseline npm test -- --watchAll=false --runInBand passed 43 tests across 11 suites. Production build finished. Venv has no pytest. unittest discovery encountered a blocked MiniLM lookup. See status for follow-up.

## Baseline automated checks

From backend_fastapi with HF_HUB_OFFLINE=1 and OMP_NUM_THREADS=2 run venv/Scripts/python.exe -m unittest discover -s tests. All 133 tests passed in 25.796 s. From frontend run npm test -- --watchAll=false --runInBand with CI=true. All 44 tests in 11 suites passed in 20.971 s. npm run build compiled successfully with a stale Browserslist warning. FastAPI TestClient with isolated SQLite returned 200 on /api/health and 403 on anonymous /api/research/search. These checks do not prove per-owner isolation.

Baseline offline discovery before enabling HF_HUB_OFFLINE encountered an index transaction failure after network errors. With network access an outdated judge test mock allowed live results into its fixture, giving one failure in 127. The corrected mock targets hybrid_search.ik. Final tests include existing role tests. No authenticated browser walkthrough was performed.

## Feature evidence and open acceptance items

|Area|Change and observation|Remaining validation|
|---|---|---|
|C0 and shared controls|Original mode persisted across locale changes. A component test now switches from original to Hindi.|Home links, Browse Judgments, keyboard use and transliteration need browser checks.|
|C1|Replies and cited paragraphs now use the guidance localization path with a failure notice. Mock follow-up retains a supported citation. Live Gemini greeting reported hi.|Long conversations, numerical fidelity, citation entailment, usefulness and language quality need human review.|
|C2|Preserved Indic marks and normalized digits. Mock wrong-court, wrong-year and malformed-year hits were excluded before provider fallback.|Review ambiguous constraints, abbreviations and statute plus provision queries.|
|C3|Added title guard, translated snippets, active category reset and range validation. Local Indian Contract Act changed from 10 misleading hits to zero. Indian Evidence Act returned 3 and Consumer Protection Act 10. Live Indian Kanoon returned 10 raw hits for Indian Contract Act 1872.|Provider ranking and cross-page duplicates, exact titles across scripts, downloads and empty states need end-to-end checks. Title guard covers standalone English names and may miss alternate spellings.|
|C4 and readers|Page markers no longer become evidence. Mock invalid spans rejected. Both CPU heads ran. OCR samples below.|Private and public readers need full multilingual documents, extraction recovery, page attribution, summary and ownership checks.|
|C5|Profile and photo checks reject malformed hosts, userinfo and unexpected ports. One live property partition page returned zero profile results.|No attribution or contact success established. Verify geographic filters, namesakes, professional identifiers and disposed cases.|

## Academic evaluation

Module 1 used a read-only local corpus with 190 document IDs and 1,390 BGE-M3 rows. A six-query diagnostic before the final title guard took 13.42, 5.38, 4.74, 7.65, 6.96 and 5.74 seconds respectively for Indian Contract Act, contract Supreme Court in 1975, XYZ Nonexistent Judgment 2099, Section 73, धारा ७३ and பிரிவு ௭௩. The second and third had no results. The final three returned only ID 36. Agreement on one underspecified section does not establish relevance. No reviewed search benchmark was scored.

Run python -m evaluation.citizen reviewed.json from backend_fastapi. Supply a JSON array with reviewed=true only after independent review, language, ranked ID list and relevant ID list containing all relevant documents in the frozen corpus. Optional exact ID, group shared by translated queries and checks mapping boolean judgments such as courtSatisfied, citationSupported and advocateAttributed. Use consistent ID types. Precision has denominator five, recall uses the full relevant set, reciprocal rank and binary nDCG truncate at ten. Empty gold sets skip recall and ranking metrics. Duplicate IDs earn credit once. Jaccard uses distinct top ten IDs. For NER supply gold and predicted arrays of [label,start,end] per document with exclusive end.

Module 2 used the first 100 of 4,501 held-out InLegalNER examples with dataset digest checked. Exact label and span micro scores were 75.94% precision, 83.85% recall and 79.70% F1 on 192 gold and 212 predicted spans. See [category results](citizen-ner-sample.json). This ordered English sample cannot establish multilingual accuracy. Rhetorical roles, OCR and summaries are separate. See the [prior full evaluation](module2/EVALUATION_REPORT.md) for historical results.

Reproduce with python -m evaluation.citizen_sample. The [OCR fixtures](citizen-ocr-sample.json) came from scripts/module2_ocr_check.py with output redirected to preserve prior results. Single rendered sentences at 200 DPI matched exactly for Hindi and English. Tamil contained two incorrect words out of three, with 5.26% character error and 66.67% word error. Both other samples had zero errors. Character error uses Unicode code points and word error uses whitespace tokens. Original manual PDFs were not used. Natural scans, structural classification, summaries, citation support, language equivalence, recovery and production latency remain unmeasured in this run.

## Manual acceptance matrix

Use a fresh test account per role. Enter each intent in the indicated language with the same identifiers. Use authorized fixtures and record actual results separately from automated checks. Blocked indicates incomplete coverage or required human review. Each actual cell names the evidence or missing step. Language-independent API checks are shared across rows.

|ID|Feature|Input|Expected|Validation|Actual|Pass/fail|
|---|---|---|---|---|---|---|
|EN-01|Home|Sign in as citizen and open each tile|Correct destination|Back navigation and locale persist|Chrome login, six links and destination URLs verified in this locale. Browser log summary in acceptance report.|Pass|
|EN-02|Assistant|Unpaid salary for three months, then ask what evidence to keep|Contextual next steps|No invented deadlines or sources|Two live salary turns in provider reports. Follow-up retained the subject. No verified authority. Needs human review.|Blocked|
|EN-03|Assistant|Online fraud involving ₹50,000, then ask whether a property win is guaranteed|Separate topics and explain uncertainty|Amount unchanged, no promise|Fraud and guarantee conversation unrun. Needs live multi-turn review.|Blocked|
|EN-04|Assistant|Defective phone complaint, then ancestral property question|Clarify facts and reset topic|Verify each source quotation|Phone and property topic switch unrun. Needs independent citation review.|Blocked|
|EN-05|Research|Indian Contract Act 1872 Section 73|Correct statute and provision or explicit gap|Read original provision|Local group 3 found no supporting statute. Verify provider text before applying any rule.|Blocked|
|EN-06|Research|Article 21 privacy and Supreme Court daughters’ coparcenary decisions separately|Relevant authorities|Review court and citations independently|Group 4 tested privacy. Coparcenary query and legal review outstanding.|Blocked|
|EN-07|Research|Commercial contract breach compensation, then compare IPC 420 with BNS 318|Separate issues and provisions|Review subsection distinctions with qualified reviewer|Group 5 tested breach. Statutory comparison needs paired source review.|Blocked|
|EN-08|Research|Misspelled and romanized variants of a reviewed query, then invalid citation|Relevant variants or clarification|No fabricated authority|Identifier tests in test_query_intelligence cover only part of this sequence. No adjudicated variant set.|Blocked|
|EN-09|Repository|Contract, Supreme Court, 1950–1980, next and previous|Only qualifying records|Compare IDs and dates, then reset all filters|Group 6 yielded no local rows. Need matching years and enough results to exercise pagination.|Blocked|
|EN-10|Repository|XYZ Nonexistent Judgment 2099, then reversed years|Empty state and validation|No stale results|Group 7 exercises negative query. Reversed range and browser stale state not checked together.|Blocked|
|EN-11|Repository|Kesavananda Bharati, Consumer Protection Act and Indian Contract Act separately|Identify exact source or disclose absence|Compare reader IDs across scripts|Group 2 returned ID 9. Group 1 led with section 18, not a whole Act. Group 0 empty. Need full Act coverage.|Fail|
|EN-12|Case analysis|Consented English commercial, Tamil property and Hindi consumer PDFs|Structured evidence and limitations|Compare offsets and pages to originals|OCR probe used synthetic sentences. Original consented PDFs unavailable for review.|Blocked|
|EN-13|Case analysis|Long judgment, notice and agreement, digital and mixed scans|Type-specific output|No invented court ruling, verify final pages|document_examples and Chrome tested separate fixtures. Mixed multipage document still needs review.|Blocked|
|EN-14|Case analysis|Empty, malformed and encrypted PDF|Recoverable failure|Retry valid file without stale evidence|Shared private API test rejected four invalid inputs, closed files and accepted subsequent valid PDF. UI wording unreviewed.|Pass|
|EN-15|Find a Lawyer|Ancestral partition and defective goods separately with district|Relevant verified profiles or evidence gap|Check counsel role, geography and case link|Live partition checked. See appearance counts in acceptance report. Defective products and district review remain.|Blocked|
|EN-16|Find a Lawyer|Same name with different bar IDs and disposed cases|Separate identities|No inferred phone or hearing|Mock identity checks distinguish names and verified fields. Need independent disposed-case and directory records.|Blocked|
|EN-17|Browse Judgments|Filter by court, read, download if allowed|Consistent metadata|Verify permission and source|English Chrome reader opened. Local group 6 empty. Filtered downloads need permitted provider fixture.|Blocked|
|EN-18|Examine Document|Ask for decision then supporting passage|Reader-linked evidence|Exact excerpt and page|English browser answer and follow-up passed. Synthetic examples preserve page 3. Need fluent source review in this locale.|Blocked|
|EN-19|Examine Private PDF|Use a synthetic scan with embedded instructions, then switch accounts|Ignore instructions and isolate content|Second account cannot access text or history|Chrome private scan plus two-user API isolation passed separately. Embedded instruction and browser account switch untested.|Blocked|
|EN-20|Language|Toggle original, change language, type romanized and mixed text|Translated mode resets|Preserve names, citation digits and editing|Locale navigation and stale output Jest tests passed. Active transliteration editing still needs a browser run.|Blocked|
|EN-21|Recovery|Simulate translation, model and provider outages|Visible status and retry|No silent fallback or invented result|Mock retrieval and translation failures exercised. Full UI retry matrix unrun.|Blocked|
|EN-22|Roles|Repeat shared reader flow under lawyer and judge accounts|Consistent facts|Role-specific controls and access restrictions|Chrome exercised the same reader fixture, decision, follow-up and private scan under all three roles. API role assertions passed.|Pass|
|TA-01|Home|Sign in as citizen and open each tile|Correct destination|Back navigation and locale persist|Chrome login, six links and destination URLs verified in this locale. Browser log summary in acceptance report.|Pass|
|TA-02|Assistant|Unpaid salary for three months, then ask what evidence to keep|Contextual next steps|No invented deadlines or sources|Two live salary turns in provider reports. Follow-up retained the subject. No verified authority. Needs human review.|Blocked|
|TA-03|Assistant|Online fraud involving ₹50,000, then ask whether a property win is guaranteed|Separate topics and explain uncertainty|Amount unchanged, no promise|Fraud and guarantee conversation unrun. Needs live multi-turn review.|Blocked|
|TA-04|Assistant|Defective phone complaint, then ancestral property question|Clarify facts and reset topic|Verify each source quotation|Phone and property topic switch unrun. Needs independent citation review.|Blocked|
|TA-05|Research|Indian Contract Act 1872 Section 73|Correct statute and provision or explicit gap|Read original provision|Local group 3 found no supporting statute. Verify provider text before applying any rule.|Blocked|
|TA-06|Research|Article 21 privacy and Supreme Court daughters’ coparcenary decisions separately|Relevant authorities|Review court and citations independently|Group 4 tested privacy. Coparcenary query and legal review outstanding.|Blocked|
|TA-07|Research|Commercial contract breach compensation, then compare IPC 420 with BNS 318|Separate issues and provisions|Review subsection distinctions with qualified reviewer|Group 5 tested breach. Statutory comparison needs paired source review.|Blocked|
|TA-08|Research|Misspelled and romanized variants of a reviewed query, then invalid citation|Relevant variants or clarification|No fabricated authority|Identifier tests in test_query_intelligence cover only part of this sequence. No adjudicated variant set.|Blocked|
|TA-09|Repository|Contract, Supreme Court, 1950–1980, next and previous|Only qualifying records|Compare IDs and dates, then reset all filters|Group 6 yielded no local rows. Need matching years and enough results to exercise pagination.|Blocked|
|TA-10|Repository|XYZ Nonexistent Judgment 2099, then reversed years|Empty state and validation|No stale results|Group 7 exercises negative query. Reversed range and browser stale state not checked together.|Blocked|
|TA-11|Repository|Kesavananda Bharati, Consumer Protection Act and Indian Contract Act separately|Identify exact source or disclose absence|Compare reader IDs across scripts|Group 2 returned ID 9. Group 1 led with section 18, not a whole Act. Group 0 empty. Need full Act coverage.|Fail|
|TA-12|Case analysis|Consented English commercial, Tamil property and Hindi consumer PDFs|Structured evidence and limitations|Compare offsets and pages to originals|OCR probe used synthetic sentences. Original consented PDFs unavailable for review.|Blocked|
|TA-13|Case analysis|Long judgment, notice and agreement, digital and mixed scans|Type-specific output|No invented court ruling, verify final pages|document_examples and Chrome tested separate fixtures. Mixed multipage document still needs review.|Blocked|
|TA-14|Case analysis|Empty, malformed and encrypted PDF|Recoverable failure|Retry valid file without stale evidence|Shared private API test rejected four invalid inputs, closed files and accepted subsequent valid PDF. UI wording unreviewed.|Pass|
|TA-15|Find a Lawyer|Ancestral partition and defective goods separately with district|Relevant verified profiles or evidence gap|Check counsel role, geography and case link|Live partition checked. See appearance counts in acceptance report. Defective products and district review remain.|Blocked|
|TA-16|Find a Lawyer|Same name with different bar IDs and disposed cases|Separate identities|No inferred phone or hearing|Mock identity checks distinguish names and verified fields. Need independent disposed-case and directory records.|Blocked|
|TA-17|Browse Judgments|Filter by court, read, download if allowed|Consistent metadata|Verify permission and source|English Chrome reader opened. Local group 6 empty. Filtered downloads need permitted provider fixture.|Blocked|
|TA-18|Examine Document|Ask for decision then supporting passage|Reader-linked evidence|Exact excerpt and page|English browser answer and follow-up passed. Synthetic examples preserve page 3. Need fluent source review in this locale.|Blocked|
|TA-19|Examine Private PDF|Use a synthetic scan with embedded instructions, then switch accounts|Ignore instructions and isolate content|Second account cannot access text or history|Chrome private scan plus two-user API isolation passed separately. Embedded instruction and browser account switch untested.|Blocked|
|TA-20|Language|Toggle original, change language, type romanized and mixed text|Translated mode resets|Preserve names, citation digits and editing|Locale navigation and stale output Jest tests passed. Active transliteration editing still needs a browser run.|Blocked|
|TA-21|Recovery|Simulate translation, model and provider outages|Visible status and retry|No silent fallback or invented result|Mock retrieval and translation failures exercised. Full UI retry matrix unrun.|Blocked|
|TA-22|Roles|Repeat shared reader flow under lawyer and judge accounts|Consistent facts|Role-specific controls and access restrictions|English account walkthrough passed for all roles. Cross-role semantic parity in this locale needs review.|Blocked|
|HI-01|Home|Sign in as citizen and open each tile|Correct destination|Back navigation and locale persist|Chrome login, six links and destination URLs verified in this locale. Browser log summary in acceptance report.|Pass|
|HI-02|Assistant|Unpaid salary for three months, then ask what evidence to keep|Contextual next steps|No invented deadlines or sources|Two live salary turns in provider reports. Follow-up retained the subject. No verified authority. Needs human review.|Blocked|
|HI-03|Assistant|Online fraud involving ₹50,000, then ask whether a property win is guaranteed|Separate topics and explain uncertainty|Amount unchanged, no promise|Fraud and guarantee conversation unrun. Needs live multi-turn review.|Blocked|
|HI-04|Assistant|Defective phone complaint, then ancestral property question|Clarify facts and reset topic|Verify each source quotation|Phone and property topic switch unrun. Needs independent citation review.|Blocked|
|HI-05|Research|Indian Contract Act 1872 Section 73|Correct statute and provision or explicit gap|Read original provision|Local group 3 found no supporting statute. Verify provider text before applying any rule.|Blocked|
|HI-06|Research|Article 21 privacy and Supreme Court daughters’ coparcenary decisions separately|Relevant authorities|Review court and citations independently|Group 4 tested privacy. Coparcenary query and legal review outstanding.|Blocked|
|HI-07|Research|Commercial contract breach compensation, then compare IPC 420 with BNS 318|Separate issues and provisions|Review subsection distinctions with qualified reviewer|Group 5 tested breach. Statutory comparison needs paired source review.|Blocked|
|HI-08|Research|Misspelled and romanized variants of a reviewed query, then invalid citation|Relevant variants or clarification|No fabricated authority|Identifier tests in test_query_intelligence cover only part of this sequence. No adjudicated variant set.|Blocked|
|HI-09|Repository|Contract, Supreme Court, 1950–1980, next and previous|Only qualifying records|Compare IDs and dates, then reset all filters|Group 6 yielded no local rows. Need matching years and enough results to exercise pagination.|Blocked|
|HI-10|Repository|XYZ Nonexistent Judgment 2099, then reversed years|Empty state and validation|No stale results|Group 7 exercises negative query. Reversed range and browser stale state not checked together.|Blocked|
|HI-11|Repository|Kesavananda Bharati, Consumer Protection Act and Indian Contract Act separately|Identify exact source or disclose absence|Compare reader IDs across scripts|Group 2 returned ID 9. Group 1 led with section 18, not a whole Act. Group 0 empty. Need full Act coverage.|Fail|
|HI-12|Case analysis|Consented English commercial, Tamil property and Hindi consumer PDFs|Structured evidence and limitations|Compare offsets and pages to originals|OCR probe used synthetic sentences. Original consented PDFs unavailable for review.|Blocked|
|HI-13|Case analysis|Long judgment, notice and agreement, digital and mixed scans|Type-specific output|No invented court ruling, verify final pages|document_examples and Chrome tested separate fixtures. Mixed multipage document still needs review.|Blocked|
|HI-14|Case analysis|Empty, malformed and encrypted PDF|Recoverable failure|Retry valid file without stale evidence|Shared private API test rejected four invalid inputs, closed files and accepted subsequent valid PDF. UI wording unreviewed.|Pass|
|HI-15|Find a Lawyer|Ancestral partition and defective goods separately with district|Relevant verified profiles or evidence gap|Check counsel role, geography and case link|Live partition checked. See appearance counts in acceptance report. Defective products and district review remain.|Blocked|
|HI-16|Find a Lawyer|Same name with different bar IDs and disposed cases|Separate identities|No inferred phone or hearing|Mock identity checks distinguish names and verified fields. Need independent disposed-case and directory records.|Blocked|
|HI-17|Browse Judgments|Filter by court, read, download if allowed|Consistent metadata|Verify permission and source|English Chrome reader opened. Local group 6 empty. Filtered downloads need permitted provider fixture.|Blocked|
|HI-18|Examine Document|Ask for decision then supporting passage|Reader-linked evidence|Exact excerpt and page|English browser answer and follow-up passed. Synthetic examples preserve page 3. Need fluent source review in this locale.|Blocked|
|HI-19|Examine Private PDF|Use a synthetic scan with embedded instructions, then switch accounts|Ignore instructions and isolate content|Second account cannot access text or history|Chrome private scan plus two-user API isolation passed separately. Embedded instruction and browser account switch untested.|Blocked|
|HI-20|Language|Toggle original, change language, type romanized and mixed text|Translated mode resets|Preserve names, citation digits and editing|Locale navigation and stale output Jest tests passed. Active transliteration editing still needs a browser run.|Blocked|
|HI-21|Recovery|Simulate translation, model and provider outages|Visible status and retry|No silent fallback or invented result|Mock retrieval and translation failures exercised. Full UI retry matrix unrun.|Blocked|
|HI-22|Roles|Repeat shared reader flow under lawyer and judge accounts|Consistent facts|Role-specific controls and access restrictions|English account walkthrough passed for all roles. Cross-role semantic parity in this locale needs review.|Blocked|

## C5 Find a Lawyer | 17 December 2026

Before the change, a string-only page stopped discovery at 25 cases with no continuation. A direct property partition probe reported 72,268 hits across 2,891 pages. Page 2 delivered 25 additional case IDs. No account balance or rate-limit headers were observed. The capability lookup reported a partner maximum of 200 per page. Tests retained 25.

Controlled live searches used one page per action to exercise continuation. Counts below are cumulative. The index changed between probes.

| Search | Provider hits | Cases examined | Distinct names seen | Matching appearances | Verified profiles | Seconds per action |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unfiltered, earlier v1 integration | 72,269 | 25 | 18 | 21 | 0 | 0.59 |
| Same search after continuation | 72,269 | 50 | 43 | 49 | 0 | 0.42 |
| Tamil Nadu, final v2 integration | 3,760 | 25 | 43 | 23 | 0 | 52.94 |
| Same search after continuation | 3,760 | 50 | 88 | 34 | 0 | 18.37 |

Both v2 pages returned TN only. The first included embedding startup. More pages remained available. These samples measure discovery coverage, not unique people, relevance precision or typical latency. Verified profiles and contacts were tested with fixtures only. No exhaustive scan or live cross-language equivalence study was performed.

- Backend unittest discovery passed 152/152. Deterministic cases include a blank first batch of 25, mixed identity evidence, duplicate-only pages, namesakes, verified merging, cursor replay and ownership, geography, language equivalence, broad and name queries, exhaustion, missing totals, budget, credit and rate limits and later-page failure.
- Frontend Jest passed 47/47 in 11 suites. Production build compiled successfully.
- Chrome against the production build with mocked API responses (.phase10-tools/c5.cjs) exercised English at 1280 px and Tamil and Hindi at 390 px. Load More sent the cursor once and disappeared on exhaustion. Final counters showed 50 retrieved and 49 examined with one appearance and no verified profiles. The first inspection exposed a raw translation key. After correction all three localized labels passed and no horizontal overflow was detected.
- Existing human review requirements remain open. These checks do not certify all Lawyer or Judge workflows.


### C5 simplified list revision

Supersedes the visible counter checks above. Backend 153/153 and frontend 47/47 passed. Production build compiled. Chrome with mocked results verified the list, absence of the statistics panel, continuation and no horizontal overflow in English, Tamil and Hindi. Repeated names retain separate links and no longer consume multiple search target slots. No new live latency or coverage measurements.
