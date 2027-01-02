# Controlled comparisons

B0 remains frozen with partial historical weight equivalence. B1 retains the original algorithms and has five indexed candidates. B2 does not exist yet. No strict dataset-only comparison currently qualifies.

a2_eval.experiment accepts B0, B1 or B2 and method lexical, dense, bm25, hybrid, graph or reranking. Supply SHA-256 controls for candidates, queries, labels, model, chunking, algorithm, ranking and metrics. Method names describe future configurations only. Use B0 and B1 lexical and dense references first. Reserve new methods for B2. For corpus experiments reconcile overlap, hold other controls constant and report scope effects. For algorithm comparisons freeze the same candidates, labels, queries and cutoffs. Record hardware, index build cost and warm/cold latency separately.

comprehensive consumes precomputed ranked IDs by query and graded ID maps plus an externally verified reviewer approval bound to the configuration. Independent custody, exhaustive candidate grades, query membership, reviewer authentication and signature verification must occur upstream. The function checks supplied metadata and label digest, not reviewer credentials. Expanded CLI execution remains disabled.
