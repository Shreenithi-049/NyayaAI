# Phase I accuracy evaluation • B0

**Decision.** Preserve this run as an offline engineering baseline. Proceed to A2 planning with B0 isolated. Definitive comparative legal claims require additional judgments, approval and a comparable generation configuration. There is no defensible single accuracy figure.

## A1.5 evidence and eligibility

The original ground-truth file passed its input SHA256 and ID checks. It contains 30 draft answers mapped to 90 queries, 15 proposed propositions, 10 assistant scenarios mapped to 30 prompts and ten summary rubrics. Of 30 case links, 29 have suggested grades and one is unjudged. Its 35 statutory, nine judicial and one regulatory checked passages are machine-reviewed. Zero independent approvals were found. The [limitations](PHASE1_BASELINE_LIMITATIONS.md) describe targeted source checks, missing evidence and uncertainty.

## A1.6–A1.8 results

| Experiment | Planned | Executed | Scored | Result | Category | Status |
|---|---:|---:|---:|---|---|---|
| BL01 English |30|30|2|1/2 provision hit at 5, MRR@10 .50|B|Completed — provisional|
| BL02 Tamil |30|30|2|0/2 provision hits, MRR@10 0|B|Completed — provisional|
| BL03 Hindi |30|30|2|1/2 provision hit at 5, MRR@10 .50|B|Completed — provisional|
| BL04 NER |100|100|100|Micro F1 .7970, macro .7768|A|Completed|
| BL05 Citation finder |15|15|0 legal|15 insufficient, no citations|C|Partially completed|
| BL06 PDF summary |10|10|10 overlap|ROUGE-1 .0474, ROUGE-2 .0120, ROUGE-L .0373|A overlap only|Partially completed|
| BL07 Assistant |30|30|0 legal|30 provider failures|C|Blocked by technical limitations|
| BL08 Service timing |296|296|296|Per-stage distributions in metrics|Operational|Completed|
| BL09 Dependency |90|90|90|30/30 responses and 24/30 nonempty per mode|Operational|Completed|
| Supplementary L-MT |30 aligned passages|60 directions|60|Mean character similarity HI .79396, TA .79400|A character comparison|Partially completed|

A and B counts refer only to the named measures. C outcomes still contribute to operational denominators. Timing includes the 60 supplementary calls, 90 control calls and one NER batch. BL09 has three offline configurations. The optional live provider condition was not run.

## Error analysis

* Local top-ten lists were nonempty for 24/30 English, 26/30 Tamil and 27/30 Hindi queries. R10 missed document 151 in all languages. R12 ranked document 154 first in English and Hindi. Tamil returned only document 153. Known-target precision lower bounds at five are .10, .00 and .10 respectively. These results concern two commercial consumer queries. English rank-set Jaccard averaged .4384 with Tamil and .5007 with Hindi, each over 27 nonempty unions. Translation causation and corpus absence remain undetermined.
* Exact NER precision was 161/212 and recall 161/192. The historical sample yielded 51 false positives and 31 false negatives. Provision F1 was .9655, statute .7568 and precedent .5625. Precedent accounted for ten extra predictions and four misses. [Detailed totals](../metrics/PHASE1_BASELINE_METRICS.json) order label counts as true positives, false positives, false negatives.
* The existing PDF helper returned source prefixes on all ten examples. These retained 0/9 reference section-number occurrences counted once per distinct number per document and 0/13 selected distinct disposition terms. This diagnostic flags omissions for review. Legal correctness is unresolved.
* All fifteen propositions were submitted verbatim. None produced an authority. All assistant prompts failed with ChatModelUnavailable. Citation verification and answer-quality denominators are zero. No observed result supports a claim of zero fabrication or safe abstention.
* English, Tamil and Hindi retrieval averaged 6.675, 7.616 and 7.414 seconds, with nearest-rank P95 of 9.532, 11.107 and 9.421 seconds. BL09 emitted disabled warnings in 30/30 disabled runs and source-unavailable warnings in 30/30 simulated outages. All retained service calls were offline. No explicit timeouts were recorded across 296 observations. No actual provider latency or live success rate was measured.

## Preserved evidence

[Configuration and hashes](../metrics/PHASE1_BASELINE_CONFIGURATION.json) · [CSV](../metrics/PHASE1_BASELINE_METRICS.csv) · [coverage](../metrics/PHASE1_BASELINE_SCORING_COVERAGE.csv) · [errors and exclusions](../metrics/PHASE1_BASELINE_ERROR_ANALYSIS.csv) · [private raw outputs](../raw_outputs/B0/) · [rerun instructions](PHASE1_BASELINE_REPRODUCIBILITY.md).

The snapshot and production logical digests matched across 190 legal document rows and all other table rows. Production and the backup database matched byte for byte. The application Python tree and eight module checkpoints matched backup copies. No production implementation, model, index or backup changes were made. Freeze these IDs for B1 and B2. Reuse the captured rankings when additional judgments become available. A generation run will be needed to assess actual assistant answers.

## A1 final preservation

Offline Phase I baseline execution completed with documented limitations. Definitive legal accuracy verification remains partially incomplete.

**Verified local backup** `C:\Users\hp\Project_separate\NyayaAI_Backups\B0_Experimental_Baseline_2026_12_31_110048`

SHA256 comparison covered 52 selected files including eight deliverables, ten retained raw streams, the excluded pilots, benchmark and evidence inputs, scripts and reproducibility metadata. All 395 record identifiers and 296 timing observations reconcile. Three prior script versions were reconstructed and matched their recorded hashes under `historical_scripts/`. The private backup contains a SHA256 manifest. Keep restricted evaluation state local. Original datasets, model weights, database and Phase I source backup remain in place and are referenced by their paths and digests.

**A2 development planning is ready.** Keep B0 frozen with original algorithms and corpus. For B1 change only the corpus. For B2 evaluate the improved algorithms on that same expanded corpus with aligned IDs and common scoring rules.

Future definitive comparisons require expanded retrieval relevance judgments, independent legal ground-truth approval, citation correctness measurements, AI assistant quality measurements, judgment-specific factual summarisation assessment, legal translation meaning preservation, live provider evaluation if subsequently permitted, and independent unseen NER evaluation.
