# A2.7.1 • Sampling and custody

The [preparer](../../corpus/prepare_review.py) retains original samples. S001–S033 add only missing document/field conflicts. S034–S049 add only missing uncertain document reviews. One domain decision covers the complete label set. No task selection used benchmark answers. Historical commercial screening has no acceptance veto.

|Partition|All documents|2024 / 2025|Task owners|Tasks|Blind pages|
|---|---:|---:|---:|---:|---:|
|Development|70|25 / 45|45|60|3|
|Held out|70|26 / 44|36|62|3|

Seed NyayaAI-A271-v1. Within year, sort by SHA256 of UTF-8 seed concatenated with document ID. Keep the two related orders together in development. Reserve the first two 2024 blind documents and first 2025 blind document for development, leave the rest held out, then fill development quotas from ranked remaining documents. Assign the complement to held-out evaluation. Every task inherits its document partition. All documents have one acceptance row. The split is prospective for future tuning. A2.6 already processed this entire corpus.

## Custody

Runtime root is evaluation/corpus/data/validation/a2_7_1. Each of development and heldout has manifest.json, review/ and comparison/. The root audit.json contains aggregate distributions. Manifests record task membership, seed, source pins and comparison and passage hashes. The preparer refuses to replace an existing workspace.

The custodian distributes only assigned source PDFs and review materials. Release only development documents and development results to anyone tuning. Exclude heldout, the original mixed queue, full A2.6 predictions and mixed annotations from tuning exports. Keep held-out materials under a separate evaluator account or restricted storage before granting developer access. Local directories and Git ignore provide workflow separation only. They cannot revoke existing repository access. Use a separate blind session before targeted prompts. Lock the evaluated method and references before held-out comparison. Report aggregates separately. No held-out label may inform corrections.

## Workload for the coordinator

- **Minimum for a disposition on every document** — 140 acceptance rows with 61 embedded checks across 52 affected documents. These comprise 36 conflicts, 21 uncertain domains, three technical inspections and one pair. Reuse the same evidence during acceptance. Select all conflicts, technical and duplicate rows, plus domain R027, R028, R029, R032, R043 and S034–S049. Unresolved cases may be deferred. This minimum does not support a full extraction evaluation.
- **Recommended** — all 140 dispositions and all 122 tasks. The extra 61 are six blind full-page inventories, six caption/date controls, 20 further domain determinations, 21 targeted mentions and eight relationships. Each full page can require many span rows. If evaluating, collect blind references first. Do not expose the above selection rationale to blind reviewers.
- **Optional** — independent second reads of settled examples, additional randomly sampled pages and rare-domain enrichment of future samples. Resolve disagreements before scoring or exclude them. No optional tasks were created.

The task allocation is purposive. The blind sample is small and the corpus was commercially selected. Missing or rare labels in one partition cannot support broad conclusions.

## V4 critical-defect group

Use [development critical index](../../corpus/data/validation/a2_7_1/development/v4/critical_index.csv) (31) and [held-out critical index](../../corpus/data/validation/a2_7_1/heldout/v4/critical_index.csv) (30) only for coordination. Each row points to an existing task. Keep the held-out index and answers out of development. A critical flag requests investigation and does not establish a defect. These enriched strata are unsuitable for prevalence estimates.

The existing development AI-assisted proposals are outside the independent reference set. Do not release them to annotators. Assign a fresh reviewer to any sample where predictions or draft answers were seen. Preserve the original three blind pages per split. Restrict reviewer exports to assigned V4 forms, the corresponding fixed page texts and PDFs. Do not distribute the mixed folder or coordinator indexes in a blind session.
