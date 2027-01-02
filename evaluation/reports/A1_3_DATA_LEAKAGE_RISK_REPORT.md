# Exposure and split controls

## Confirmed exposure

D03's ZIP hashes equal backend_fastapi/module2_local/InLegalNER originals. The [Phase I dataset card](../../docs/module2/DATASET_CARD.md) records approved access, version, grouping and deduplication. The [trainer](../../backend_fastapi/scripts/module2_train.py) updates on train, scores dev and evaluates test before and after training. The [model card](../../docs/module2/MODEL_CARD.md) reports development selection. This establishes use of the same dataset family and repeated test inspection. It does not prove gradient updates used test rows.

[Historical selector](../../backend_fastapi/evaluation/citizen_sample.py) takes the first 100 converted test records. SHA-256 of ner.jsonl matched the installed model metrics version, 88330a58ccaf412610e8916b2fc0d30b3e40707cd37f3b2a94c345b5109c0634. All 100 matched unique official test judgment records by exact text and ordered spans, totalling 192 spans. Reuse [the recovered pointers](../benchmarks/D03_ner100.csv) as a historical replication. Do not manufacture a replacement random holdout. No preamble examples are represented. Unknown encoder pretraining, related judgments, previous human inspection and potential cross-task transfer remain.

## Exact overlap screen

The preparation script compared hashed NFKC, case-folded, whitespace-normalized strings after joining sentence lists. It found zero full-text intersections between D01 and D02 PCR, D03 records and D02 L-NER, D03 train and test, or D04 train and test. D02 PCR is IL-PCR and L-NER comprises 105 full documents. Different segmentation and excerpts can hide identical cases. Reconcile provider IDs, parties, dates and parallel versions before claiming disjointness. D04 and D05 are literally views of D02 and cannot count as independent replications.

D06 opaque hashes revealed one byte-identical TXT shared by validation and test. This does not establish duplicate labeled pairs. Check pair reversal, shared nodes, case clusters and graph leakage after licence approval. The original ZIPs and pre-existing extracted trees remain untouched.

[Historical diagnostics](../../docs/citizen-review-search.json) contain 24 prior development queries. No normalized exact match among the 90 new D07 retrieval formulations. Related legal topics or shared facts remain possible. Do not reuse historical rankings as gold. The [Phase I roles corpus](../../docs/module2/DATASET_CARD.md) used OpenNyAI InRhetoricalRoles, with separate JURIX work and synthetic smoke fixtures. No documented direct D02 RR training link established. No verified absence of pretraining overlap for other retrieval, summarization or translation models.

## Controls

Keep test answers inaccessible to prompt construction, indexing, tuning and training. Freeze hashes, split by case family, hold out near-duplicates and translated variants together, and log exclusions ahead of final scoring. Store original extracts, predictions and independently reviewed labels separately. No file deletion or deduplication performed.
