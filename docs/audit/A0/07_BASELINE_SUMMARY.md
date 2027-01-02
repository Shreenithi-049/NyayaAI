# NyayaAI A0 | Baseline, 2026-12-27

**Decision:** address privileged registration and verify isolation before relying on dashboard results. Establish a reviewed retrieval baseline before adding corpus volume. Source inspection and SQLite aggregates cannot establish professional reliability.

- [01 Architecture](01_ARCHITECTURE_AUDIT.md) maps 33 React paths including wildcard and 59 FastAPI handler registrations. Local launch from backend_fastapi selects nyayaai.db. No live process binding confirmed.
- [02 Features](02_FEATURE_INVENTORY.md) counts 6 Citizen, 5 Lawyer and 4 Judge quick actions. Shared repository and examination shortcuts add two placements each. Similarity and brief share a card. Recent activity is separate.
- [03 Models](03_MODEL_ALGORITHM_INVENTORY.md) traces SQL and NumPy retrieval, lexical reranking, BGE-M3, MiniLM, local IndicTrans2, IndicXlit, PDF and OCR, BERT entity and role extraction, rules, template drafting and external services. All inference untested. Gemini selected without a visible key. OpenAI alternative unselected.
- [04 Dataset](04_DATASET_FAISS_AUDIT.md) finds 190 records, 189 valid source rows, 183 representative identities, 142 distinct nonblank raw bodies and 1,390 BGE-M3 chunk vectors across all 190 records. Six surplus provider identities and one nonnumeric ID. No orphan chunks, unexpected dimensions or slice mismatches found. No FAISS artifact or active integration found. Actual unique legal matters and commercial coverage unresolved.
- [05 Gaps](05_IMPLEMENTATION_GAPS.md) prioritizes A0-01 privileged role assignment, document scope, error disclosure, unavailable generation, thin evidence, heuristic judicial confidence and citation relationships, missing authentication on alternate comparison and partial-success paths.
- [06 Manual plan](06_MANUAL_TESTING_PLAN.md) starts with auth and privacy, then retrieval, professional evidence, documents, assistant, discovery, drafting and language failures. Repeat every test in en, hi and ta.

## Boundaries

No application startup, API calls, test execution, model loading, downloads, migrations, backfills, repairs or writes outside these reports. Historical 159 backend and 48 frontend passes remain unverified. Runtime dependencies, deployment overrides, service quotas, live response quality, private-file contents, training datasets, model weights and archive internals were excluded. No claims about whether an unrelated process changed state. No application, database, dataset or index modifications by this audit.
