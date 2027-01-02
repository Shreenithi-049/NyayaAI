# A2.2 benchmark plan

Use [A1 local counts](../A1_3_DATASET_AVAILABILITY_AUDIT.md), [manifest](../../datasets/DATASET_MANIFEST.csv), local Parquet schema checks and [A2.1 ID isolation](A2_1_BENCHMARK_ISOLATION_REPORT.md). Numbers below describe local splits unless explicitly identified as published. Metrics follow the cited papers. Freeze exact scorer versions, averaging and cutoffs before comparison. No benchmark run.

## S05 ? IL-PCSR

[Paper, table 3 and appendix C.3](https://aclanthology.org/2025.emnlp-main.738.pdf) and [repository](https://github.com/Exploration-Lab/IL-PCSR). Gated [CC BY-NC-SA 4.0 release](https://huggingface.co/datasets/Exploration-Lab/IL-PCSR) with additional research-only and non-redistribution conditions. Four Parquets in evaluation/datasets/IL-PCSR. No local train. Dev and test each 627. Separate pools of 3,183 precedent and 936 statutory candidates. Query and precedent rows contain id, text, case_title, date, jurisdiction and rhetorical_roles. Statutes carry id, provision_name and text. Hide relevant_statutes, relevant_precedents and both relevant ID arrays from query and candidate features. Score statute and precedent retrieval separately using macro F1@k, MAP and MRR. Follow appendix k rules. Handle the one empty precedent set in each split explicitly. No additional acquisition.

## S06 ? AILA 2019

[FIRE overview](https://ceur-ws.org/Vol-2517/T1-1.pdf), [Zenodo release](https://zenodo.org/records/4063986) and [CC BY 4.0 record](https://api.datacite.org/dois/10.5281/zenodo.4063986). Fifty factual situation queries, ten training and forty test. No separate development split established. Rank 2,914 case texts or 197 statute provisions against query-specific relevant IDs derived from citations. Gold can omit relevant authorities. MAP primary, precision at ten and reciprocal rank via trec_eval. ZIP member names, exact relevance encoding and delimiters remain unchecked. No local copy identified. Optional later download only if historical comparison is approved. Even the published 20.7 MB archive would consume nearly the full audit allowance.

## S07 ? IL-TUR

[Published task metrics](https://aclanthology.org/2024.acl-long.618v2.pdf) and [gated CC BY-NC-SA 4.0 data](https://huggingface.co/datasets/Exploration-Lab/IL-TUR). Use the 24 Parquets in evaluation/datasets/IL-TUR. No additional acquisition. Only PCR uses ranked candidate relevance among these six local tasks.

|Task|Train / dev / test or supplied sets|Input and gold|Paper metric|
|---|---|---|---|
|L-NER|3 folds of 35|text and typed spans|strict macro F1|
|RR|80 / 10 / 10 documents across CL and IT|sentence text, labels and three experts|macro F1|
|LSI|42,750 / 10,181 / 13,019|text and multilabel statute IDs against 100 statutes|macro F1|
|PCR|827 / 118 / 237 queries|text with relevant_candidates on both sides, respective pools 4,320 / 1,023 / 1,727|micro F1@K|
|SUMM|7,030 / absent / 100|document and reference sentence lists|ROUGE-L|
|L-MT|6,516 directional pairs grouped by acts, CCI FAQ and IP|src, tgt and language codes|BLEU|

## S08 ? OpenNyAI

[Code and split documentation](https://github.com/Legal-NLP-EkStep/legal_NER) lists Apache-2.0 for the repository. Apply the [MIT dataset card and gate](https://huggingface.co/datasets/opennyaiorg/InLegalNER) separately. Existing evaluation/datasets/Indian Legal NER includes three ZIPs and Label Studio JSON. Train/dev/test contain 9,435/949/4,060 judgment units and 1,560/125/441 preambles. Text to character spans with 14 types. No ranking queries or relevance files. [Paper](https://aclanthology.org/2022.nllp-1.15/) reports precision, recall, strict F1 and type-match diagnostics. No additional acquisition.

## Isolation before future scoring

Keep labels, answers, expert annotations, gold summaries and translations in a scorer-only view. Never import benchmark rows into production. Retain independently sourced legitimate candidate judgments even when referenced in gold. Maintain a separate namespace and crosswalk for source, task, split and ID. Compare normalized text, citation, CNR, translated variants and related cases against training, prompt examples and Module2 conversions. Cluster overlaps before development. Use authorized train and dev only for tuning, keep held-out queries inaccessible until scoring and document historical exposure. Preserve B0 and freeze identical B1/B2 candidate sets. Report benchmark-pool and application coverage separately.
