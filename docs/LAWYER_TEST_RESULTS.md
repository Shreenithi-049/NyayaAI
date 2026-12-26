# Lawyer validation · 17 December 2026

## Controlled before and after

The FastAPI TestClient probe in backend_fastapi/evaluation/lawyer_probe.py overrode authentication and injected a synthetic 98-ranked candidate at retrieval. The request was “Commercial arbitration requires written consent”. One unrelated fixture contained a bail submission and a dismissal. The probe exercised the actual route handlers, ranking consumers, citation and draft logic. It does not measure the provider or corpus.

| API workflow | Before | After |
|---|---|---|
| Advanced Research | Synthetic unrelated matter in supporting_authorities | [] |
| Argument Research | Synthetic unrelated matter - 1. Counsel submitted that bail is granted. | Insufficient case evidence for a source-backed submission. |
| Citation Finder | Synthetic unrelated matter in primary_authority | None |
| Comparison | Synthetic unrelated matter in similar_cases | [] |
| Professional brief | 1. Counsel submitted that bail is granted. 8. The petition is dismissed. | The petition is dismissed. |
| Assistant | No recorded pre-change output | HTTP 503 on hello with external generation disabled. No live quality claim. |

The first five calls returned 200 both times. Synthetic positive and negative tests in tests/test_lawyer_evidence.py also cover an exact numbered statement, a missing reporter string, negation, qualification, unnumbered passages, cross-statute collisions and draft source mismatch. These records are engineering fixtures only.

## Browser and regression

The authenticated harness in .phase10-tools/lawyer.cjs used the compiled React application, genuine login and temporary SQLite users from evaluation/lawyer_sandbox.py. External hosts were blocked. No production accounts or user documents were used. The development server rejected allowedHosts. The first Windows server failed with 10014 and was replaced by the selector loop. The second run authenticated in en, ta and hi. It submitted English synthetic input in each UI locale. L1, L2, L3, comparison and brief each returned 200 in each locale (15/15 requests). The synthetic brief title rendered three times. No sampled horizontal overflow or raw lawyer translation keys at 1280 px English and 390 px Tamil/Hindi. This check sampled the DOM shortly after response. It preceded the final entity display and grouped provision edits.

There were three HTTP 503 responses from /api/citizen/assistant, twelve HTTP 503 responses from /api/translation and browser resource failures while nonlocal hosts were blocked. These are not passing assistant or localization checks. No live legal synthesis, long-document latency, OCR, independent precision@5, outcome accuracy, multilingual semantic equivalence or current-law verification measurement. A labeled benchmark and a configured provider run are needed. A successful HTTP response alone does not establish relevance.

- Frontend npm test -- --watchAll=false --runInBand passed 48 tests across 11 suites. npm run build compiled successfully after the entity UI change. Browserslist data warning remains.
- API role regression uses TestClient with an injected user identity and real role guard. Two roles were denied both recent and brief endpoints. A second lawyer saw no other account's recent entry. The private fixture was inaccessible to the lawyer through the brief endpoint. A stored public entity was returned without the private entity.
- The existing document reader owner test ran in the regression suite. No fresh end-to-end private PDF, cross-account chat storage or full Citizen and Judge browser certification.
- Reproduce offline in backend_fastapi with HF_HUB_OFFLINE=1 and OMP_NUM_THREADS=2 using the project virtual environment, python -m unittest discover -s tests and python -m evaluation.lawyer_probe. For browser checks provide the same fresh LAW_TEST_PASSWORD to python -m evaluation.lawyer_sandbox and node ../.phase10-tools/lawyer.cjs. The sandbox generates a fresh secret and database, listens on loopback 8021 and disables provider credentials.

Final backend run passed 159/159 tests in 29.889 seconds. test_lawyer_follow_up_filters_unsupported_sources used a mocked turn plan, two excerpts and a mocked answer. History reached the second generation call. The unrelated bail excerpt and its generated paragraph were excluded. This verifies control flow, not live model quality. git diff --check passed.

### L4 identity check

Bare numeric IDs remain compatible for unique results. When the provider and repository IDs point to different documents, the API returns HTTP 409. Select the source to send local- or ik- followed by the number. The API regression resolved two different synthetic orders for 1234. The React test recovered from 409, submitted local-1234 and rendered the disposition and uncertain entity label. This change was tested in Jest and FastAPI following the authenticated browser run.
