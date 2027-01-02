# A2.6 • Offline verification

The corpus suite passed 72/72 in 8.472 s (51 existing and 21 focused tests). See [tests](../../corpus/test_enrich.py) and [commands](A2_6_FINAL_CLOSURE.md). Coverage includes caption and date constraints, missing and conflicting fields, names and roles, statutory ambiguity and historical frameworks, reporter and local citation matching, multi-label and unknown classifications, source offsets and uncertain boundaries, duplicate and language cases, resume, legal status and disk protection.

An interim test exposed a single-page multi-label problem. Trial inspection also found false provision matches for Scheduled and S.C.R. and a reporter following an author note. Rules were corrected, tests rerun and the isolated trial refreshed before expansion.

## Controlled pilot

Select technical flags, then short records across year and historical screening groups, then long records to ten. The corrected set included five documents per year, four provisional, three uncertain, three screening rejected and all three flagged documents. It produced 80 text metadata fields, 2,001 mentions including 952 statutory and 298 judicial references, 15 domain assignments and 1,283 relationship candidates. One date disagreement remained open. Evidence checks passed, warnings and review gates persisted and classifications extended beyond commercial law. Active processing took 3.993 s, 11.84 s with preflight.

## Full check

The remaining 130 completed in 73.729 s including preflight. Repeat execution found 140 cached, zero pending in 7.697 s. Output hashes, identities, historical outcomes, pending review, page slices, mention references and relationship targets were checked. All 41,083 mentions mapped, all 24,540 relationship records traced. This establishes traceability only. See [metrics](A2_6_DOCUMENT_ENRICHMENT_METRICS.csv).

## Independent reference preparation for A2.7

[Queue](A2_6_MANUAL_VALIDATION_QUEUE.csv) contains 73 tasks across 57 documents. Historical strata contribute 44 provisional, 13 uncertain and 16 rejected tasks. Tasks cover 25 domains checks, 21 mention checks including statutory and citation examples, eight relationships, six blind inventories, six metadata checks, three technical flags, three conflict samples and one identity pair. All independent fields are blank.

1. After approval, hide system values, references, predictions and historical outcomes. Give reviewers only source IDs, pages and task scope. For the six blind inventories independently transcribe every in-scope entity, statutory reference and citation, including repeats and unresolved forms. Record page, line, exact span, type and any explicit target. Freeze this inventory before revealing outputs.
2. Independently inspect captions, bylines and dates, and read issues and dispositions for domain decisions. Check quoted attribution and same-docket dates. Inspect flagged source pages visually. Record expected values and evidence before comparison.
3. Compare by document, page, span and type. Record unmatched gold items as missing in separate rows, unmatched predictions and wrong values as incorrect, and ambiguity separately. Mark one outcome per check, reviewer and date. Obtain independent adjudication of disagreements. Review all 36 conflicts beyond the sample before relying on affected fields.
4. Extend blind sampling across years, lengths, domains and outcomes before estimating recall. Keep targeted examples separate from representative estimates. Do not derive truth from predictions or extrapolate pilot coverage to multilingual accuracy.
