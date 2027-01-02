# A3 implementation handoff

NyayaAI: An Integrated AI Platform for Semantic Legal Research and Multilingual Intelligence

Verify A2_I_FINAL_HANDOFF.json and its companion checksum, then validate referenced file hashes from the repository root. Reproduce A2_12_EVALUATION_PROTOCOL.md offline. Use evaluation/corpus as the code base and evaluation/reports/a2 for reports. Preserve all A2.11 hashes. Create a separate B2 namespace for candidate manifests, schema, chunk IDs, vectors, graph, configuration and tests. No B1 writes or implicit promotions.

Start with provenance and evaluation contracts, then candidate generation and routing. Prioritize A3.8 as a research experiment. Compare retrieval with graph traversal enabled and disabled on identical seeds and frozen candidates. A graph display alone cannot test retrieval.

|Task|Existing code and data|Implementation and dependencies|Tests, resource limits and research boundary|
|---|---|---|---|
|3.1 BM25 lexical retrieval|b1_research.py and pilot text|Build a B2 inverted index after 3.11, pin normalization and parameters|Exact terms, ties and empty inputs. Measure postings size. No B1 score reuse|
|3.2 BGE-M3 multilingual dense retrieval|a2_eval.py dense_adapter, 47 pilot vectors|Version query interface after 3.11 and retain checkpoint identity|Three-script routing, dimension and memory checks. Real inference requires separate authorization|
|3.3 Reciprocal Rank Fusion|b1_retrieval.py and grouped source IDs|Fuse ranks from 3.1 and 3.2 with fixed cutoff and tie rule|Duplicate IDs, absent lists and deterministic ties. Cap candidates. No raw score addition|
|3.4 Optional cross-encoder reranking|b1_research.py evidence windows|After 3.3 evaluate a separately approved local checkpoint|Tiny shortlist, timeout and fallback tests. Skip without RAM, rights or weights|
|3.5 Structure-aware legal chunking|structure.py, process.py and mapped paragraphs|After 3.11 create new span IDs and B2 vector namespace|Reconstruct pages and boundaries. Estimate vector growth first. Never relabel B1 vectors|
|3.6 Entities, dates, amounts and events|enrich.py, rules_2711.py and expansion mentions|After 3.5 add typed event records with units, uncertainty and page evidence|Conflicting dates, currencies, role ambiguity and negation. Stream documents. Candidates only|
|3.7 Statutory and judicial links|statutory_links.py, consolidate.py and registries|After 3.6 resolve typed edges with versions and abstention|Ambiguous citations and unresolved editions. Cache IDs. No inferred treatment|
|3.8 Heterogeneous legal graph retrieval|citation_links.csv, A2.9 links and relationship candidates|After 3.3, 3.7 and 3.11 seed from ranked judgments, traverse typed judgment, provision, statute, event and entity edges, retrieve additional evidence and return paths|Bound depth and fan-out, deduplicate cycles, isolate partitions and test path attribution. Compare recall, latency and unsupported edges with ablations after labels|
|3.9 Evidence verification|a2_eval.trace, b1_research.py and original offsets|After 3.5 and 3.7 validate path endpoints and selected passages|Tamper, stale checksum and missing-page tests. Fetch only selected passages. Traceability cannot prove propositions|
|3.10 Multi-domain routing|domains.py, taxonomy.json and 12 concepts|Route explicit intents to 3.1 through 3.9 with clarification|Mixed domains, ambiguity and unsupported languages. Cap fan-out. No silent translation|
|3.11 Shared provenance|common.py, b1_v2.py and source manifests|First define immutable source, version, transformation, licence and span records|Replay hashes, deny restricted paths and test drift. Store references instead of payload copies|
|3.12 Evaluation and comparisons|a2_eval.py, test_a2_eval.py and A2.12 handoff|Freeze controls before implementation and rerun after each component|Determinism, scope and label gates, paired comparisons and memory timing. No independent metrics before sign-off|

Use the 6 GiB preflight and 2 GiB runtime RAM thresholds, 8 GiB disk reserve and 128 MiB pilot margin as minimum safeguards. Rebudget before larger indexes. Do not acquire or infer automatically. A2(II) remains open. This handoff starts no A3 work.
