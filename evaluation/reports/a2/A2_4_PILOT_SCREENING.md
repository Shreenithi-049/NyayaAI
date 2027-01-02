# A2.4 pilot screening - final audit, 31 December 2026

**107 provisionally relevant, 17 uncertain, 16 rejected. All 140 remain legally unreviewed.** Screening is an automated triage step. The [closure report](A2_4_FINAL_CLOSURE.md) covers transport, integrity, preservation and exact handoff inputs.

## Observed yield

|Acquisition cohort|Readable|Provisional|Uncertain|Rejected|Provisional yield|
|---|---:|---:|---:|---:|---:|
|Initial 2024|51|24|13|14|47.06%|
|Revised 2025|89|83|4|2|93.26%|
|Combined|140|107|17|16|76.43%|

Overall yield rose 29.37 percentage points from the initial cohort. Both source year and selection strategy changed. The cohorts cannot isolate the effect of the new ranking rules. These percentages measure screening yield. They provide no estimate of legal accuracy, retrieval accuracy or recall across the source collection.

The earlier S01 metadata checks found descriptions for 0/856 rows in 2023, 162/782 in 2024 and 907/1,075 in 2025. The earlier 2021 and 2022 probes found none. The original two-year reranking would have displaced 14 previously acquired IDs. The revised queue retained all 51 ledger identities and prioritized issue descriptions, statutory phrases and commercial context, with a bounded exploration share. No network verification was repeated for closure.

## Evidence and technical checks

The audit independently reopened each PDF in PyMuPDF and extracted all pages. No repairs, unreadable files or empty pages were observed. Normalized document hashes matched the screening cache. For every provisional decision, at least one recorded indicator and page supported each assigned domain. All 1,638 stored normalized passages across the full collection, including contextual and competing signals, matched their referenced pages and contained their reported terms. A matching passage can still be a quotation, incidental reference or unrelated remedy.

[Screening records](../../corpus/data/processed/screening.json) contain the reasons, scores, indicators and passages. Use the [handoff manifest](../../corpus/data/manifests/pilot_handoff.json) outcome field to keep uncertain and rejected documents separate without moving or copying PDFs. Only provisional records contribute to the table below. Primary means the first ranked domain in the stored labels.

|Domain|Primary|Including secondary|Original target for 100|
|---|---:|---:|---:|
|Contract|27|42|20|
|Arbitration|38|40|20|
|Recovery|14|19|12|
|Commercial procedure|4|6|13|
|Damages|1|9|10|
|Injunction|6|19|10|
|Corporate and insolvency|15|19|10|
|Intellectual property|2|4|5|
|Total|107|158 assignments|100|

Contract and arbitration account for 65 of 107 primary labels (60.75%). Secondary mentions can conceal a shortage of judgments where the issue is central.

* **A2.7 validation** should prioritize damages, commercial procedure, injunction and intellectual property. Check whether each is central to the holding, verify decision identity, completeness, relevance, provenance and publication conditions, and adjudicate uncertain cases separately. Record a reviewer and reasons. The goal is 100 distinct legally validated judgments. Only seven of the 107 provisional cases can fall short before replacements are needed if none of the uncertain cases qualify.
* **A2.8 expansion** should recalculate deficits from validated primary domains. Against the original indicative targets the current provisional gaps are nine damages, nine procedure, four injunction and three IP. Target those topics before adding more common categories. Do not promote labels automatically to fill quotas.

No acquisition or legal validation command is part of this closure.
