# Reuse and isolation

A1.3 records seven dataset entries. A1.4-review.1 lists 30 retrieval intents and 90 language instances. Checked the 12 benchmark source sizes and the preparation script SHA against evaluation/benchmarks/BENCHMARK_MANIFEST.json. A1.5 source pins were checked by the statutory preflight. The ground-truth preparation report records pending approval. No protected queries, answers or annotations were opened.

evaluation/scripts/b0.py and b0_metrics.py provide historical runs, ID extraction, coverage and timing summaries. The latter reads answer material at import time, so it was inspected as code only. b0_verify.py documents baseline verification. evaluation/corpus/evaluate_review.py implements signed reviews, spans, linking and label metrics. paired.py and paired_lock.json govern independent comparisons. Their review data is outside this run.

a2_eval.py reuses b1_research.Research, b1_retrieval.methods, pinned script detection and no-plan multilingual search, V2 source checks, guards, timing conventions and batch release checks. New functions cover parallel groups, result tracing and rank metrics. Development identities are technical fixtures. No independent relevance labels were available.
