# Lawyer acceptance and retest matrix

Each browser retest should run in English, Tamil and Hindi, using equivalent native-language inputs and a reviewer for each language. Compare the original authority, not only translated text. Status applies only to the stated checks. TEST_RESULTS refers to LAWYER_TEST_RESULTS.md.

| ID | Workflow and input | Expected validation | Actual and evidence | Status |
|---|---|---|---|---|
| L0-01 | Login and visit dashboard in each locale | Authenticated workspace | Three logins in Chrome, TEST_RESULTS | Pass |
| L0-02 | Two lawyer accounts and one saved brief | Account-scoped types and dates only | One then zero events, test_brief_and_account_boundaries | Pass |
| L1-01 | Commercial consent vs bail submission | No supporting case | Empty list, lawyer_probe | Pass |
| L1-02 | Section 34 IPC vs Section 34 BNS and bare number | Reject cross-act and ambiguous matches | test_statutes | Pass |
| L1-03 | Unfamiliar procurement dispute, court and time filters | Independently validate top five and time scope | No independent gold set | Blocked |
| L2-01 | High-ranked unrelated judgment | Exclude from draft | No citation, lawyer_probe | Pass |
| L2-02 | Direct numbered statement then remove citation | Only first eligible | test_no_draft_from_retrieval_rank | Pass |
| L2-03 | Conflicting oral and written contract terms | Review both sides and exhibits in three languages | No professional review | Blocked |
| L3-01 | Counsel submission and qualification | Neither becomes primary | test_no_draft_from_retrieval_rank | Pass |
| L3-02 | Multiple propositions on jurisdiction and remedy | Check separate and combined relevance and later treatment | No annotated treatment graph | Blocked |
| L4-01 | Prior prayer and final dismissal | Isolate operative order | lawyer_probe | Pass |
| L4-02 | Stored entity and private upload | Only public source entity shown | test_brief_and_account_boundaries | Pass |
| L4-03 | Conditional interim orders and conflicting relief | Review outcome and party orientation | No annotated outcomes | Blocked |
| L5-01 | Greeting with providers disabled | Genuine generated reply | 503 in three locales, Chrome | Fail |
| UX-01 | Switch report languages | Fully translated prose and intact identifiers | Translation 503s, Chrome | Fail |
| RBAC-01 | Judge and Citizen request lawyer history and briefs | 403 on each | test_brief_and_account_boundaries | Pass |
| QA-01 | Browse and open an unfamiliar judgment | Check canonical document and paragraph | Full browser journey pending | Blocked |
| QA-02 | Examine scanned judgment and synthetic private PDF | Verify OCR, entities, owner access, isolation | Reader owner test only, no new OCR benchmark | Blocked |
| QA-03 | Ask follow-up, sign out and change account | No conversation leakage | No authenticated cross-account browser run | Blocked |

Acceptance remains partial. No proposed precision, validity or legal quality targets have been certified.

L5-02 controlled follow-up passed. The input was 'Which evidence?' after a dispute over written consent. Expected prior-turn context and only relevant excerpts. The mocked test_lawyer_follow_up_filters_unsupported_sources retained one source and one supported paragraph.

### L4 identity check

Bare numeric IDs remain compatible for unique results. When the provider and repository IDs point to different documents, the API returns HTTP 409. Select the source to send local- or ik- followed by the number. The API regression resolved two different synthetic orders for 1234. The React test recovered from 409, submitted local-1234 and rendered the disposition and uncertain entity label. This change was tested in Jest and FastAPI following the authenticated browser run.
