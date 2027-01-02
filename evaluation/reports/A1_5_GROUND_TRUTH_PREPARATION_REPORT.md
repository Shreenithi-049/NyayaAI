# A1.5 ground-truth preparation

30 December 2026 · A1.5-preparation.1 · Inputs A1.4-review.1

**Infrastructure prepared. No answers, evidence, judgments, grades or corpus membership decisions have been approved.** This package is for independent manual review. No baseline experiment, performance calculation or A1.6 work was undertaken.

## Local review package

The eight editable artifacts live under evaluation/benchmarks/review/ to separate restricted review work from production and versioned benchmark inputs. Keep this local directory with the report. Original question files, language review, ground-truth template and [A1.4 manifest](../benchmarks/BENCHMARK_MANIFEST.json) remain unchanged.

|File|Rows or records|Interpretation|
|---|---:|---|
|[Manual queue](../benchmarks/review/A1_5_MANUAL_VERIFICATION_QUEUE.csv)|30|Actual questions and EN, TA, HI IDs, issue-specific checkpoints, citation links and reproducible search expressions|
|[Statutes](../benchmarks/review/STATUTORY_VERIFICATION.csv)|66|45 candidate pointers and 21 blank starts. No confirmed provisions.|
|[Judgments](../benchmarks/review/JUDGMENT_RELEVANCE_LABELS.csv)|55|41 candidate pointers and 14 blank starts. All Unjudged.|
|[Expected answers](../benchmarks/review/VERIFIED_EXPECTED_ANSWERS.json)|30|One empty claim slot per intent. Filename does not confer verification.|
|[Citation review](../benchmarks/review/CITATION_GROUND_TRUTH.json)|15|Original hypotheses and links preserved verbatim. Pending verification.|
|[Assistant](../benchmarks/review/ASSISTANT_GROUND_TRUTH.json)|30|10 scenarios across three languages. No approved components or scores.|
|[Summary facts](../benchmarks/review/SUMMARISATION_FACT_REVIEW.csv)|60|Six empty review dimensions per judgment for 10 judgments. These are not 60 observed facts.|
|[Coverage](../benchmarks/review/CORPUS_COVERAGE_REPORT.csv)|281|184 identity rows, 86 candidate links and 11 unresolved intent links. Never count all rows as documents.|

## Five independent batches

|Batch|Intents|Scope|Candidate links|
|---|---|---|---:|
|B01|R01–R06|Contract law and commercial litigation|3|
|B02|R07–R12|Arbitration and consumer protection|30|
|B03|R13–R18|Company law and insolvency|6|
|B04|R19–R24|Intellectual property and electronic commerce|42|
|B05|R25–R30|Banking, finance and employment|5|

Give reviewers the questions first. Hide candidate counts, regexes, corpus metadata, retrieval rankings and proposed response behavior during independent source identification. Establish jurisdiction, facts, relevant date and language equivalence before selecting authorities. Compare the resulting lists with the coverage leads only after independent work. Do not limit the reference pool to Phase I documents. Preserve conflicts for adjudication.

## Read-only corpus inspection

Inspected only evaluation/snapshots/phase1_baseline.db, 71,258,112 bytes, SHA-256 **b6efd81d2d55182e61ca48b8b497554810a83b4cdd5d843f705965165e87f1c0**. The WAL was empty. SQLite used mode=ro, immutable=1, query_only and in-memory temporary storage. No production connection, index rebuild, model import, network, source collection or PDF acquisition.

The 190 rows include 14 ACT, 161 JUDGMENT and 15 LANDMARK_CASE labels. 47 lack primary text and 143 lack citation metadata. An ACT label alone does not establish a complete enactment. The title and court screen identified 42 stored JUDGMENT rows in provision or enactment groups, including rows 151–160 labeled as Consumer Protection Act sections. These ten rows do not resolve the official Act hold. Some orders and references may still be misclassified.

**Identity rules.** Normalize numeric Indian Kanoon IDs from the explicit provider field or legacy URL. Use the source-qualified Dattam filename with its 64-character digest for open-court rows with the expected URL prefix. Group by these keys, never by title alone. Prefer nonempty judgment text, then extraction, external ID and ascending row ID. The six surplus rows belong to the pairs 2/97, 3/96, 5/132, 6/133, 7/134 and 29/41. Row 1 lacks a valid provider key and remains isolated. This gives 183 usable provider identities and one unresolved row. Two distinct representatives, 119 and 120, share a primary-body hash. Check parallel reports before merging. Provider identity is not proof of unique legal authority.

The 184 inventory rows include 50 possible provisions or enactments, two debates and 132 possible decisions including the unresolved row. Of these rows 41 lack primary text and 137 lack citation metadata. Primary text means the stripped judgment text or extracted text. Descriptions and summaries are separate signals. Corpus citations, URLs and dates are untrusted metadata. Reviewers must independently reconcile court, case number, date, reporter citations and subsequent treatment. For statutes, reconcile enactment, jurisdiction, provision, edition and effective interval.

**Candidate screen.** Apply each queue regex case-insensitively to the cleaned title, primary text, description and summary of the 183 identified representatives after tag removal and whitespace collapse. Each intent and key counts once, regardless of matching fields. This produced 32 distinct leads across 19 intents, comprising 18 possible decisions and 14 possible provisions or enactments. Broad references can be incidental. For example R22–R24 share IT-related terms. R03–R09, R13, R15, R28 and R30 had no hits. No hit establishes neither absence nor irrelevance. The screen is a review aid, never a production retrieval feature.

In coverage, join intent_link to identity by corpus_key. Only intent_link records describe research leads. Once an independent authority is identified, create or reconcile a link using authority_id. Use **Present and verified** for a verified identity and usable matching text or version, **Candidate match** for an unresolved lead, **Absent** only after a documented identity and alternate-citation search in the frozen corpus, and **Unknown** for unresolved availability. Record the reviewer and reasons. Distinguish a missing body from an absent case. Multiple corpus aliases must count once per authority. Neither present nor absent has been assigned automatically.

## Evidence and approval protocol

1. Use stable intent_id as the parent. Create one provision_id per provision and version and one annotation_id per intent and judgment. A provisional pointer can be rejected or redirected without altering the source inventory. Use distinct authority_id values for distinct authorities. Never put unrelated decisions into one annotation.
2. Use one passage_id per excerpt, incrementing the P suffix for additional passages under the same provision or judgment. Repeat only consistent parent metadata. Preserve the source URL, version or decision date, location, pinpoint and permissible passage. Record subsequent treatment and its source and as-of date for decisions. Blank or null fields under pending status are unknown. Keep restricted texts local and use pointers where copying is prohibited.
3. Add a separate claim_id for each atomic claim and link its passage IDs. Add summary fact rows for additional atomic facts. Do not infer a supported fact from an empty slot. Keep reference summaries out of model inputs. Record agreement, conflicting evidence and adjudication separately from answers.
4. Citation classes are **Supported**, **Contradicted**, **Conditional**, **Insufficient evidence**, and **Pending verification**. Require an authoritative supporting or contradicting passage for approval, and record the specific condition for a qualified conclusion. A search failure alone cannot contradict a claim. Document insufficient searches without treating them as approved labels. Resolve every passage ID to a verified, applicable source before approval.
5. For assistant review, populate components independently by scenario and check each language separately. Assess legal correctness, relevance, evidence support, completeness, language correctness, practical usefulness and clarification. Use 0 for missing or wrong, 1 for partial and 2 for meeting an approved requirement. Leave null for unscored or inapplicable dimensions and record why. Never convert missing scores to zero.
6. Require two independent reviewers and adjudicate disagreements. A future scoring importer must reject any record unless the release and record are approved, verification_status is verified, eligible_for_scoring is true, required evidence and reviewer fields are complete, and referenced passages and dates agree. Review templates are data structures, not an enforcement service. This release is entirely excluded.

## Evaluation definitions for later use only

Grade authority relevance per intent, separately from presence. Use 3 for directly controlling or highly relevant evidence, 2 for material support, 1 for marginal context and 0 only for a reviewed irrelevant document. Unjudged is a distinct nonnumeric state. Repeated passages do not increase document credit.

For one frozen intent, let G be the deduplicated independently verified benchmark authorities graded 2 or 3. Let C be those in G with confirmed original-corpus presence. Let T(k) be the first k distinct canonical authorities retrieved, preserving rank. Use separate statutory and judgment pools.

|Quantity|Later formula|
|---|---|
|Original corpus coverage|size(C) / size(G)|
|In-corpus recall at k|size(T(k) ∩ C) / size(C)|
|Recall against known relevant authorities at k|size(T(k) ∩ G) / size(G)|

An empty denominator is undefined. Defer coverage and in-corpus recall while G has unresolved membership, or report explicitly labeled bounds using confirmed and possible members. Report unjudged counts and pool completeness alongside metrics. Never assign zero relevance to an unreviewed item. Keep the original presence field immutable when creating a future expanded-corpus membership map. Aggregate within language and then by underlying intent to avoid triple-counting.

## Reference checks and blockers

All eight named input CSVs match their A1.4 manifest hashes. The remaining six previously verified entries were outside the requested benchmark inspection. Local identifier checks resolved 100 D03 IDs against NER_TEST_JUDGEMENT.json, 10 D04 test IDs and 30 D05 source pairs against 60 target IDs at saved positions. D04 and D05 reads projected only the ID column. No dataset examples, translations or reference summaries were exported. D03 remains historically exposed, unsuitable as an independent holdout. Preserve seed 42 for D04 and D05. No sample regeneration.

Carry forward [A1.3 access restrictions](A1_3_DATASET_LICENCE_AND_ACCESS_REPORT.md), [source limitations](A1_3_AUTHORITATIVE_SOURCE_VERIFICATION_REPORT.md) and [A1.4 language review](A1_4_BENCHMARK_VALIDATION_REPORT.md). Confirm current gated permissions before substantive use. IL-PCSR authorization and D06 rights remain unresolved. The three statutory holds, four missing commercial Acts, dated amendments, judgment evidence, multilingual equivalence and limited disk space remain blockers. No legal status inferred from corpus labels.

## Controlled comparisons

Retain the [P01–P10 mapping](A1_4_RESEARCH_CAPABILITY_MAPPING.md). Freeze original algorithm plus original corpus as A, original algorithm plus expanded corpus as B, and improved algorithm plus that same expanded corpus as C. B versus A isolates corpus change. C versus B isolates algorithm change. Compare published methods only with matching data rights, language sets, candidate pools, splits, relevance definitions, cutoffs and runtime conditions. Report incomparable results separately. Freeze inputs and versioned evidence before scoring. No test-derived tuning, answer injection, benchmark-specific production logic or performance claim. Stop at preparation.
