# A2.7.1 • Reviewer workflow after approval

Work offline in your assigned v4/ folder. Use [development index](../../corpus/data/validation/a2_7_1/development/review/index.html) or [held-out index](../../corpus/data/validation/a2_7_1/heldout/review/index.html) only as authorized after the blind session. Import UTF-8 CSV columns as text to preserve IDs, dates and Unicode. Save as comma-separated UTF-8 with unchanged headers and IDs. Index links point to local PDFs at physical pages. If the viewer ignores the page fragment, use the worksheet page. Paths in pdf are repository-relative. The source URL documents provenance. No download is needed.

1. **Blind session first.** The coordinator supplies only blind.csv, inventory.csv, matching pages/ files, assigned PDFs and [annotation guidelines](A2_7_ANNOTATION_GUIDELINES.md). Avoid the index, other tasks and comparison files during this session. For each task copy its inventory row for every occurrence. Enter start, end, entity_type, normalized_value, applicable target and attribution, evidence, reviewer and ISO review_date. Record any doubt in uncertainty. Mark expected_value in blind.csv as complete only after exhaustive review, including a verified empty page. Sign that page row with evidence too. Seal these sheets with the coordinator before other prompts.
2. **Targeted review.** Use index.html, source passages and the complete judgment where necessary. Fill expected_value, evidence, reviewer and review_date. Leave uncertainty empty unless unresolved. On metadata.csv put the title in expected_value and ISO date in expected_date. In conflicts.csv use expected_value for the single requested field including dates. Enter ? for uncertainty or NA for inapplicability. In domains.csv use labels.csv codes. In mentions.csv give type, surface, normalization and applicable role/link. In relationships.csv give both endpoints and relation. In duplicate.csv check both linked PDFs. In technical.csv record visual findings, impact and escalation. Empty header-only files require no action.
3. **Acceptance is separate.** Complete one acceptance.csv row per assigned judgment. Reuse reviewer evidence from related tasks. Verify document identity, publisher and attribution, restrictions on publication or redistribution, completeness, metadata, document type, general legal relevance, duplicate status and remaining issues. Record reviewer name, qualification, date and evidence. Recommend accept, defer or exclude with reasons. Escalate unresolved rights, identity, material text loss or substantive doubts. An authorized legal reviewer must decide. Leave legal_status pending and production_eligible false in this workspace. A hash match or a commercial label cannot authorize acceptance.
4. **Custodian freeze.** Resolve independent disagreements without revealing predictions or mark uncertain. Preserve the sealed blind files. Check signatures and archive acceptance separately. Freeze only after the intended sample is finished. Use the [evaluation protocol](A2_7_EVALUATION_PROTOCOL.md). Never edit frozen references to fit system output.
5. **Separate adjudication after freeze.** Only the authorized comparator opens comparison/predictions.json. Match by task ID. Enter outcome and evidence_mapping independently in comparison/adjudication.csv, with rationale, reviewer and review_date. Use correct, incorrect, missing, uncertain or NA for outcome. Use correct, incorrect, uncertain or NA for mapping. Check whether the cited passage actually supports the prediction. Leave unexamined rows blank. Archive this worksheet with the run.

No real judgments have been adjudicated in A2.7.1.

## Current V4 worksheet locations

Start in [development/v4](../../corpus/data/validation/a2_7_1/development/v4/) or [heldout/v4](../../corpus/data/validation/a2_7_1/heldout/v4/) under evaluation/corpus/data/validation/a2_7_1. These replace the original blank forms for new independent entries. The unchanged sibling review/pages files supply source text and review/labels.csv supplies taxonomy codes. Record qualification, reviewer, evidence and ISO date for each completed task and inventory item. Preserve document and page keys when copying an inventory row. Keep one placeholder for a confirmed empty inventory. Start and end in assignment forms fix the review window within the indicated physical page. Domain decisions require reading the full decision. Never edit anchors.json.

~~~powershell
$root = '.\evaluation\corpus\data\validation\a2_7_1'
$split = 'development'
$forms = Join-Path $root "$split\v4"
Invoke-Item -LiteralPath "$forms\blind.csv"
Invoke-Item -LiteralPath "$forms\inventory.csv"
# After the blind session
Invoke-Item -LiteralPath $forms
Invoke-Item -LiteralPath "$forms\acceptance.csv"
~~~

Only the independent held-out custodian should substitute heldout. For acceptance, technical_admission reports file checks only. Fill source_review after checking originals and document unresolved issues. Keep professional_validation and legal_status pending and production_eligible false. A recommendation does not promote a record.
