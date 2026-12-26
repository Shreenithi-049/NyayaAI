# Lawyer Dashboard implementation status

Updated 17 December 2026. Current stage is partial acceptance and diagnostic follow-up. The initial audit, controlled failure reproduction, first implementation pass and regression run are complete. See LAWYER_TEST_RESULTS.md for actual outputs and LAWYER_ACCEPTANCE.md for unresolved gates.

| Area | Root cause and change | State |
|---|---|---|
| L0 | No account-level activity list. Five recent types and dates plus quick links and the shared assistant. | Implemented but awaiting independent review |
| L1 | Ranked documents became authority by default. Now require evidence before classification and keep discovery leads separate. | Partially implemented |
| L2 | Every result entered the argument and draft. Local opposing research, issue gaps, source checks and final draft consistency checks added. | Partially implemented |
| L3 | First result won and case titles stood in for citations. Citation metadata must occur in source text. Compound fallback remains lead-only. | Partially implemented |
| L4 | Brief route only showed comparison. Integrated both tabs, stored source entities, factual excerpts and closing order extraction. Removed simulated scores. | Partially implemented |
| L5 | Lawyer-specific context was minimal. Added professional instructions and source filtering. Mocked follow-up passed. Live generation disabled in isolated test. | Blocked by external dependency |
| Common actions | Continued using shared reader, private PDF and assistant services. Reader ownership regression passed. Full browser retest pending. | Partially implemented |

## Implementation inventory

- backend_fastapi/app/api/lawyer.py and app/services/{judicial_evidence,legal_research_service,argument_research_service,citation_service,case_brief_service,citizen_chat_service,assistant_guide}.py.
- frontend/src/App.js, pages/DashboardPage.js, pages/DashboardOutput.test.jsx, pages/lawyer/LawyerResearchShared.jsx, services/lawyerService.js and i18n/translations/{en,ta,hi}.json.
- backend_fastapi/tests/test_lawyer_evidence.py, evaluation/lawyer_probe.py, evaluation/lawyer_sandbox.py and .phase10-tools/lawyer.cjs.
- No production schema, checkpoint, credential or environment changes. The sandbox uses temporary SQLite data, a temporary secret and disabled providers. No new dependencies or Judge features.

Backend 159 tests and frontend 48 tests passed. Production build compiled. Authenticated Chrome submitted 15 successful research requests across three locale settings. Three assistant and twelve translation calls returned 503. These results do not demonstrate multilingual legal equivalence.

## Exact continuation

Re-run the synthetic browser matrix against a provider-enabled test environment with authorized test credentials and network access. The isolated fixture deliberately disables providers. Capture translated report completion and error recovery, compare native-language propositions, exercise the NER display and source navigation, then check cross-user PDF and chat isolation. Never use client facts for evaluation.

Remaining engineering work includes improving low-recall exact holding and denial rules, reliable context and quotation boundaries, statutory version metadata, multi-act association, treatment and ratio validation, conditional and non-English outcome coverage, and richer fact comparison. The current rule engine cannot certify binding authority or legal accuracy. Evaluate on independently labeled commercial and noncommercial judgments before releasing professional-quality claims.

### L4 identity check

Bare numeric IDs remain compatible for unique results. When the provider and repository IDs point to different documents, the API returns HTTP 409. Select the source to send local- or ik- followed by the number. The API regression resolved two different synthetic orders for 1234. The React test recovered from 409, submitted local-1234 and rendered the disposition and uncertain entity label. This change was tested in Jest and FastAPI following the authenticated browser run.
