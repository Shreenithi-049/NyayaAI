# Independent custodian handoff • no execution in development

1. Restrict access to the held-out custodian. Supply only frozen page texts, original PDFs and blank V4 forms. Follow [guidelines](A2_7_ANNOTATION_GUIDELINES.md) and [protocol](A2_7_EVALUATION_PROTOCOL.md). Annotate exhaustive inventories first. Exclude anyone exposed to predictions for their assigned cases. Obtain independent adjudication, reviewer qualifications and signatures before reveal.
2. Validate and freeze the held-out reference snapshot once. Archive the printed digest externally. Lock 2.6.1 against the A2.6 configuration and 2.7.11 against the release manifest configuration. Expected SHA256 for rules_2711.py is daacb19c68f4ad87cb954e9fc61d5625357e60649166d166633dad318288ecfb and for run_2711.py is a5f6292576ed9145a3ef08f65c64ff0af8a558396e755804ced50d43ee391f34. Compare the custodian split digest with a trusted pre-evaluation copy. Never tune after reveal.

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
$tool = 'evaluation/corpus/evaluate_review.py'
& $py -B $tool heldout --v4 --validate
# Proceed only with complete approved independent references
$gold = & $py -B $tool heldout --v4 --freeze
$gold
# After lock, enter the independently verified split manifest digest
$pin = Read-Host 'Trusted held-out split SHA256'
& $py -B evaluation/corpus/run_2711.py --custodian-split-sha256 $pin
~~~

3. Preserve the original comparison directory. The runner outputs full records in evaluation/corpus/data/processed/a2_7_11/release/heldout. The existing scoring CLI is pinned to the original comparison export. Do not swap its files. An evaluator must prepare a separate task projection for the revised records before paired scoring. For each task join by document ID and physical page. Project inventory offsets, type, normalized value, target and role, resolve statute mention IDs to normalized targets, project the same metadata fields and complete domain lists. Keep unmatched targeted spans missing. Check page hashes, task keys, exclusions and coverage. Use identical partition-local citation registries for both versions or report resolution separately as noncomparable.
4. Randomize system order for independent comparison decisions. Maintain separate signed adjudication files. Call evaluate_review.evaluate with the same verified frozen data and codes, each version's projected predictions and corresponding decisions. Report separate denominators, misses, uncertainty, coverage and paired differences. No recall from targeted checks. Archive inputs, projections, hashes and evaluator version. Do not expose held-out per-case results to tuning. No professional acceptance or production promotion follows from scoring.
