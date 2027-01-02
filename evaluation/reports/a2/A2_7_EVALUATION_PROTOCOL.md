# A2.7.1 • Prospective evaluation protocol

[Evaluator](../../corpus/evaluate_review.py) and [focused synthetic tests](../../corpus/test_review.py) use the standard library. The full offline suite passed 82 tests including ten new tests. No pilot accuracy scores were calculated.

## Commands after independent annotation and authorization

Run from the repository root. Each freeze creates a single exclusive frozen.json containing the split, manifest digest and independent task rows with inventories. It refuses blank workspaces and existing snapshots. Store the printed digest independently. A digest detects change when compared with the trusted copy. Keep reviewer originals and independent sign-off separately.

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
$tool = 'evaluation/corpus/evaluate_review.py'
& $py -B -m unittest discover -s evaluation/corpus -p 'test_review.py'
& $py -B $tool development --v4 --validate
# Only after independent references are signed and approved
$devHash = & $py -B $tool development --v4 --freeze
$devHash
~~~

After development adjudication, use the recorded digest.

~~~powershell
& $py -B $tool development --v4 --frozen $devHash
~~~

Only the independent evaluator may run the following in the held-out workspace. Freeze before opening comparisons. Complete comparison/adjudication.csv between the freeze and score commands.

~~~powershell
& $py -B $tool heldout --v4 --validate
$heldHash = & $py -B $tool heldout --v4 --freeze
$heldHash
# Pause for authorized adjudication.
& $py -B $tool heldout --v4 --frozen $heldHash
~~~

In a fresh shell restore the trusted hash variables from the custodian record. Archive stdout, software version, prediction digest, adjudication file and its hash. Never pool splits. A rerun uses the existing snapshot. Revisions require a separately controlled evaluation round.

## Denominators

- Require independent expected values, evidence, reviewer and date. Exclude uncertain, unreviewed and NA tasks. Count statuses separately. Any uncertain inventory span excludes that page until adjudication. Verify completeness manually before freeze. An omitted occurrence on a page marked complete can bias results.
- Exhaustive pages alone contribute mention TP, FP, FN. Match within task, document and physical page, same type and exact span. Relaxed comparison additionally permits overlapping spans of identical normalized value. Greedy one-to-one assignment minimizes boundary distance first, then row order. Remaining predictions are FP and remaining references FN. Exact-match normalization and citation attribution are separate checks. Local and unresolved external formal citations both count as cited for attribution.
- Precision is TP/(TP+FP), recall TP/(TP+FN), F1 is 2TP/(2TP+FP+FN). Undefined metrics are JSON null. Targeted mention and relation comparisons use signed correct and incorrect decisions for conditional precision only. Missing examples cannot establish recall there.
- For independent provision and formal citation targets on complete pages, coverage is attempted exact-span links divided by known applicable reference targets. Accuracy uses correct targets among attempts. Missing mentions reduce coverage. Blank, ? and NA links are excluded. Citation targets use local IDs and statute targets use normalized instrument names.
- Metadata field accuracy uses case-folded NFC and whitespace-normalized equality for independently supplied applicable fields. Unresolved predictions against known values fail. Conflict-heavy estimates are conditional on the selected sample.
- Domain decisions require exhaustive label sets. Per-label counts use the union observed in reviewed references or predictions. Micro-F1 pools counts. Macro-F1 averages observed label F1 values. No absent-label credit. Interpret unknown separately from substantive labels.
- Evidence mapping uses signed, reasoned correct versus incorrect adjudications on reviewed tasks. Geometric text alignment alone does not establish semantic support. Acceptance recommendations, technical checks and pair disposition do not become extraction scores.

No current held-out benchmark labels, tuning or corpus corrections are part of this protocol.

## V4 metric and validation details

Use --v4 throughout a run. Validation is read-only and permits a blank workspace. It checks task keys, fixed assignment values, passage hashes, inventory bounds, completed row signatures and status gates. It cannot authenticate a reviewer or prove a page is exhaustive. The evaluator reads only named independent forms. It ignores AI-assisted drafts. V4 snapshots live under v4/frozen.json. Comparison files remain in the sibling comparison directory.

The 13 focused synthetic tests passed. citation_extraction measures formal citation detection on complete inventories only. normalized_entities requires exact span, type and normalized value. An unresolved system target reduces coverage without counting as a wrong attempted link. Unknown reference targets are excluded and counted separately. relationship_attribution measures correct versus incorrect signed targeted decisions. It has no recall denominator. Only exhaustive pages support mention recall. Domain F1 requires complete independent label sets for whole documents. These measures cannot validate any Phase II module end to end.
