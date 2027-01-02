# A2.7 • Exploratory development diagnostics

AI-assisted reference proposals only. No frozen reference, independent benchmark or legal accuracy estimate. Exact matching requires the same task, document, physical page, Unicode start, exclusive end and type. Count occurrences once. The pre-existing AI drafts are not independent human annotations.

|Assignment|Candidates|Predictions|Exact matches|Boundary disagreements|Wholly missed candidates|Spurious amounts|
|---|---:|---:|---:|---:|---:|---:|
|R004|1|1|0|0|1|1|
|R006|3|0|0|0|3|0|
|R012, excluded|19|8|3|4|12|1|

Only R004 and R006 have complete AI inventories without open span questions. Combined TP 0, FP 1, FN 4. Exploratory precision 0/1 = 0%, recall 0/4 = 0%, F1 0%. The four candidates are all personal names. One false detection was a currency-like suffix. This sample is too small to estimate general performance. No per-page precision for R006 because it has no detections.

R012 has six uncertain occurrences. The table describes literal overlaps on that page without scoring it. Three exact overlaps include one uncertain Vyas mention. Four boundaries differ, including C.G. without Patel and names extended across sentences. No aggregate accuracy for all three pages. No blind statutory, citation or financial positives. Their recall is unavailable.

## Targeted comparison

- 57 targeted assignments include 30 uncertainty flags. No targeted recall or F1. Metadata controls agree on six fields. All 19 conflicts remain unresolved. No denominator treats a null conflict as a wrong date.
- Of ten targeted mention prompts, nine proposed spans agree with the prompt boundaries. R059 proposes [1189,1273) instead of [1189,1218). Role ambiguity and duplicate types prevent interpreting this as accuracy. Two extra same-span anchors occur at R044 and R051.
- R048, R060 and R062 are unresolved. No verified wrong attempted target was found. R063 needs identity review. One relationship endpoint and its supporting anchor agree. One duplicate flag and one technical warning were examined.
- Domain sets coincide on six of 22 tasks, with three of those six reversing primary order. Primary labels coincide on 12 of 22. These are descriptive comparisons including uncertain proposals. No independent domain scores.
- All 23 inventory surfaces, 112 targeted evidence ranges and 38 exported metadata or mention anchors matched page text at their coordinates. No coordinate mismatches detected. Geometric agreement can coexist with wrong semantic boundaries. Candidate quotes collapse whitespace and escape controls. Offsets refer to original text.
- Source disagreements, provisional label choices and missing target IDs remain distinct from confirmed extraction defects. The purposive English sample cannot support multilingual or population estimates.
