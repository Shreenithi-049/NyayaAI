# A2.7 • Consolidated validation record

## Scope and evidence

The original 73 assignments plus 33 conflict checks and 16 uncertain-domain checks produce 122 tasks. The 61 critical references are a subset. Independent acceptance forms cover 140 judgments separately. The document split is 70 development and 70 held out. The latter's 62 tasks remain pending. Development covered 57 targeted proposals and three inventories containing 23 candidate occurrences. Thirty targeted proposals and six occurrences have uncertainty flags. These drafts have no independent human approval.

A2.6 version 2.6.1 covers 140 English Supreme Court judgments, 3,874 pages, 41,083 mentions, 16,636 statutory references, 7,424 citation or case-name mentions and 24,540 relationship candidates. The original 36 metadata conflicts, 21 uncertain domain assignments, three technical warnings and one OCR review page remain historical checkpoints. Development findings below concern only the selected subset.

## Reproduced development diagnostics

The closing audit regenerated the [metrics](A2_7_DEVELOPMENT_BEFORE_AFTER_METRICS.csv) in memory from pinned inputs and compared every CSV cell successfully. The original and revised columns use identical development proposals.

|Measure|2.6.1|2.7.11|
|---|---:|---:|
|Exact candidate matches across three pages|3|12|
|Boundary disagreements|4|0|
|Wholly missing occurrences|16|11|
|Spurious monetary detections on these pages|2|0|
|Linked provisions of 5,317|1,278|1,426|
|Unlinked provisions|4,039|3,891|
|Statute mentions without resolved identity|431|1,039|
|Local citation links under different registries|18|5|
|Primary agreement|12/22|19/22|
|Complete label-set agreement|6/22|12/22|
|Conflicting dates / benches|13 / 6|13 / 6|

**Exploratory F1 rose from 0% to 100%** on four proposed personal names on two AI-assisted development pages, R004 and R006. TP/FP/FN changed from 0/1/4 to 4/0/0. Both pages informed the corrections. R012 contributes descriptive counts only because six occurrences were uncertain. There is no independent, corpus-wide or multilingual accuracy estimate. Prediction-only prompts supply no recall denominator.

Currency boundaries and numeric requirements removed suffix matches. Contextual name patterns improved initials and sentence breaks. Role filtering removed an identical generic person and counsel overlap. Date provenance and separate judicial roles preserve contested evidence. Prior statute definitions and local section headings supplied textual links. Issue and body cues reduced some incidental commercial classifications.

Of 164 newly linked provisions and 16 lost links, correctness still needs sampling. Wider generic detection exposes 1,018 unresolved and 21 ambiguous instrument mentions. The corrected partition has 1,782 unresolved formal citations, five local matches and 140 self citations. Historical citation counts used different lookup pools. The paired adapter restores identical pools for future comparison. R025 and S034 lost primary agreement, R028 remains disputed and ten complete label sets differ. Human adjudication remains necessary.

## Readiness

Rechecked evidence and endpoints for 19,613 revised mentions and 12,321 relationship candidates across 70 judgments. Structural support does not establish legal correctness. The paired development smoke run previously aligned 60 tasks on both versions. Closure reverified the lock and ran all 113 tests once. Independent review, scoring and professional acceptance are separate future decisions.
