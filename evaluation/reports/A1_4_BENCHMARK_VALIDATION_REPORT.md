# A1.4 benchmark validation

29 December 2026 · A1.4-review.1 · Offline structural review

**Decision.** Preserve the A1.3 selections. No structural repair was needed. The review package is ready for human review. Its content has no legal or linguistic sign-off.

## Evidence and boundaries

The [manifest](../benchmarks/BENCHMARK_MANIFEST.json) records filenames, byte counts, SHA-256, schemas, IDs, ordered selectors, proposed classifications and review-template creation hashes. The [dataset registry](../datasets/DATASET_MANIFEST.csv) and JSON version agree across seven records. Used the [selection report](A1_3_EVALUATION_DATASET_SELECTION.md), [availability audit](A1_3_DATASET_AVAILABILITY_AUDIT.md), [leakage report](A1_3_DATA_LEAKAGE_RISK_REPORT.md), benchmark README and [preparation code](../scripts/a1_3_prepare.py). No script rerun or raw dataset inspection. Offsets are zero-based. SHA-256 fixes this review snapshot. Cross-version identity before this snapshot is supported by prior documentation only.

|Original CSV in evaluation/benchmarks|Observed checks and limitations|
|---|---|
|D07_retrieval90.csv|R01–R30 each have exactly one en, ta and hi instance. All 90 instance IDs equal intent plus language suffix. Each group has one domain. All 90 strings distinct after normalization.|
|D07_assistant30.csv|A01–A10 have one prompt per language. All 30 IDs and normalized prompts distinct. Ten scenarios, not 30 independent matters.|
|D07_citation15.csv|C01–C15 are unique unverified hypotheses with 15 distinct valid retrieval links. The hypotheses must never be used as answers.|
|D03_ner100.csv|100 distinct IDs and offsets in the 4,060-row NER_TEST_JUDGEMENT.json range. Span counts sum to 192. Ordered historical first 100, no seed. No preambles. Prior test exposure makes this replication only.|
|D04_summ10.csv|Ten distinct IDs and test offsets within 0–99. All seeds 42. Only document fields may reach the summarizer.|
|D05_lmt30.csv|30 unique source IDs with matching HI and TA suffix pairs. 15 cci_faq and 15 ip, all seed 42. Both row sets within the respective 1,460 and 1,020 row ranges. 60 translations planned. No Acts subset.|
|assistant_review, citation_review, translation_review, dependency_checks, response_time CSVs|Five header-only instruments. Zero observations as intended. Link passage_order to D05 order, proposition_id to C IDs and instance_id to the appropriate language-specific row.|

All six populated CSVs have complete, nonblank fields, unique headers and consistent widths. D03–D05 order fields are contiguous from one. D07 origin is new_A1.3. Prior checks of corpus membership, translation alignment and historical NER correspondence are inherited from A1.3. Pointers alone cannot re-establish those properties.

## Distribution differences

Each original domain has three intents. The proposed seven-way crosswalk below is a single primary grouping for comparison. It makes no determination of governing law. For example, R21, R25 and R29 seek restraint in three different source domains. R26 remains a general banking remedy question. R22 remains in electronic commerce. No source label changed.

|Proposed group|IDs|Observed|Recommended|Difference|
|---|---|---:|---:|---:|
|Contract disputes|R01–03|3|6|−3|
|Arbitration|R07–09|3|6|−3|
|Commercial Courts Act topics|R04–06|3|4|−1|
|Insolvency|R16–18|3|4|−1|
|Specific relief and injunctions|R21, R25, R29|3|4|−1|
|Other commercial disputes|R10–15, R19–20, R22–24, R26–28, R30|15|3|+12|
|Dedicated ambiguous or negative controls|None|0|3|−3|

The original files do not encode difficulty or expected behavior. Proposed labels in the manifest are reviewer aids only. Basic means one focused rule, intermediate requires qualifying facts or procedure, and advanced combines competing conditions, timing, jurisdiction or multiple regimes. Complexity is an estimate, independent of measured model performance.

|Difficulty|IDs|Observed|Recommended|Difference|
|---|---|---:|---:|---:|
|Basic|R01, R07, R12, R15, R22, R28|6|9|−3|
|Intermediate|R03–06, R10–11, R13, R16, R20–21, R23–24, R26, R29–30|15|12|+3|
|Advanced|R02, R08–09, R14, R17–19, R25, R27|9|6|+3|
|Negative or ambiguous|None explicitly designed|0|3|−3|

A negated condition such as no urgent relief is not a negative control. Missing location, value or dates may require clarification but do not supply a prespecified abstention test. Retain the current set and document this gap before any separately versioned expansion.

## Language and overlap

Strict UTF-8 decoding, NFC, expected-script presence and control/replacement-character checks passed for all retrieval and assistant texts. No numeric digits or currency or section symbols occurred in retrieval. No explicit named Act with year, numbered provision, subsection or monetary amount was identified in the triplets. There is therefore no meaningful statutory identifier preservation test here. Spelled-out quantities, exclusions and ordering need human checks.

Compared 435 pairs per language after NFKC, case folding, punctuation replacement and whitespace normalization. Python SequenceMatcher with autojunk disabled found no pair at or above the 0.80 screening threshold. Highest ratios were 0.4780 English R10/R30, 0.5422 Tamil R23/R29 and 0.5053 Hindi R19/R29. These are character similarity diagnostics. They cannot establish semantic uniqueness. R04–06 distinguish procedure, forum and evidence. R07–09 address appointment, seat and award review. R28–30 distinguish restraint, confidentiality and costs. No clear unrelated issue combination or duplicate intent identified.

[Multilingual review](../benchmarks/MULTILINGUAL_REVIEW.csv) carries one checkpoint per triplet. Prioritize mediation versus arbitration R04/R07, seat versus venue R08, insolvency terminology R16/R17, independent contracting R20, secured creditor R26 and debt chronology R27. Reviewers must compare parties, factual conditions, negation, exceptions, remedy and question type against English and each other. Record corrections separately and resolve both language statuses before sign-off. No fluent validation claimed.

## Leakage and review safeguards

A1.3 found no exact normalized overlap with its 24 development prompts. Possible semantic and training overlap remains. D04/D05 reuse D02, so do not count their outcomes twice. Do not expose manifest hints, linked hypotheses, reference texts or reviewer decisions to retrieval, generation, tuning or training. Keep any independent NER holdout outside the historical selector. Do not use restricted D06 material or unapproved gated datasets.

[Ground-truth form](../benchmarks/GROUND_TRUTH_REVIEW_TEMPLATE.csv) uses R IDs, copied English issue prompts and C cross-references only. All evidence, corpus-presence, expected behavior, answer and grade fields are blank. Pending means unassessed. Keep reviews separate from the blank original. Never infer a missing authority from a blank field.
