# A2.7 • AI-assisted development review

All 60 development assignments examined. No independent decisions or legal approvals. The [runtime directory](../../corpus/data/validation/a2_7_1/development/ai_assisted/) is Git-ignored. Use the task ID to join files. Existing drafts were checked against V4 assignments and saved separately before opening the development prediction export. No held-out sources or comparisons were used.

|File|Contents|
|---|---|
|inventory.csv|23 retained source occurrences across three physical pages. Citation attribution set to NA for non-citations.|
|targeted.csv|57 proposals with source evidence and 30 uncertainty flags.|
|span_diagnostics.csv|One comparison per inventory occurrence plus two unmatched detections.|
|task_diagnostics.csv|All 60 tasks with proposals and system values.|
|source_hashes.json|Pre-comparison hashes of original development CSVs, rechecked after writing.|

All three page texts equalled their PDF text layers. Physical pages 5, 26 and 19 contain 2,498, 2,480 and 2,086 Unicode code points respectively. No transcription mismatches found. Each contains one U+0008 in running furniture. Exclude folios, running titles, generic court references and book titles. Preserve repeated names, line breaks and variant spellings. All 16 types were considered. Only person, location and date had qualifying candidates. R012 page 19 prints 12/2/92 at [1952,1959). Page 6 mentions 12 June 1992. The proposed February reading remains unresolved. Check the two Vyas and two Anna references and the Jeevo variant separately.

## Targeted findings

- Three current-caption controls agree on both title and date. All 13 source dates in conflict are one day earlier than the printed caption. The alternate extractor found all 13 printed dates. Six single-name source entries differ from multi-judge captions. All 19 reconciled fields remain null. Establish the source field semantics and signed dates independently. There is no evidence here of a hearing or precedent date being substituted.
- R044 explicitly names respondent counsel. R052 identifies a former judge serving as arbitrator. R051 names the respondent Union of India, while the collective suffix may exceed the government name. Do not infer defendant or petitioner status from caption order. R045 is an appeal heading. R054 preserves Rs.100 Crores in an attributed submission. No independent numeric conversion test was possible.
- R048 has a cited SCC reference, corroborated on physical pages 19 and 25. A matching local ID is unestablished. R059 is quoted litigation, with a proposed longer case name ending before footnote 4. The inventory pages contain no substantive current-judgment formal citation. No precedent treatment inferred.
- R060 and R062 remain unlinked despite explicit context. R063 has a resolution flag without the specific Act expansion. R071 correctly points from the document to the statute mention at p5 [1816,1831). A mention endpoint alone cannot establish a canonical enactment or current applicability.
- Domain review used issues, reasoning and outcomes, including the express reservation of recovery remedies in S042 and the necessary-party reasoning in S047. Review the central issue separately from a secondary label. The 22 AI proposals span 23 codes. Historical commercial screening played no eligibility role.
- R073 compares Supreme Court Civil Appeal 1808 of 2020, Kalyani Transco, 2025 INSC 621 and 1165. The May decision rejects the resolution plan and the September decision upholds the NCLAT judgment. Retain both and verify intervening history. R001 physical p8 has controls at offsets 2 and 1046. The earlier visual inspection found no obvious loss. No OCR performed.

## Handoff

The [queue](A2_7_HUMAN_VERIFICATION_QUEUE.csv) contains 30 high, 21 medium and nine low priority rows. Use it for assisted verification only. Separate independent reviewers must not see candidate answers. The [register](A2_7_EXTRACTION_DEFECT_REGISTER.csv) lists four defect-bearing tasks, 19 source conflicts, three unresolved references and 26 review cases. Eight supported tasks remain in the queue as controls. No automatic corrections or changes to acceptance. See [diagnostics](A2_7_DEVELOPMENT_DIAGNOSTIC_METRICS.md) and [recommendations](A2_7_CORRECTION_RECOMMENDATIONS.md).
