# Independent custodian • A2.7.12(A)

These are future steps for the authorized evaluator in a separate restricted workspace. Execute from the repository root. Stop on any nonzero exit code. Preserve raw bytes, versioned hashes and the original files. Never authorize an incomplete or contaminated sample.

## 1. Prepare independent references

Use evaluation/corpus/data/validation/a2_7_1/heldout/v4. Release only blind.csv, inventory.csv, the matching review/pages text and PDFs for the first session. Follow [annotation guidelines](A2_7_ANNOTATION_GUIDELINES.md). Annotate all 16 supported types within the full fixed pages. Record every repeated occurrence, exact Unicode offsets and evidence. Use complete only after exhaustive checking. For a truly empty inventory retain the placeholder row. For citation and provision targets enter the verified local ID or instrument name, ? if unresolved or NA if inapplicable. Seal these sheets before releasing targeted prompts.

Complete metadata.csv, conflicts.csv, domains.csv, mentions.csv, relationships.csv, duplicate.csv and technical.csv where assigned. Include the entire ordered domain set with primary first. Do not add tasks to header-only worksheets. Use critical_index.csv for coordination. Record actual reviewer identity, professional qualification, ISO review date and source evidence for each signed row and occurrence. Record uncertainties explicitly. Keep acceptance.csv separate. Leave professional validation and legal status pending and production eligibility false. No predictions or AI drafts may be used to prepare reference answers.

## 2. Validate and freeze once

Confirm the trusted lock digest independently. Validate the intended 62 rows including all three exhaustive inventories manually. The historical freeze command alone cannot establish sample completeness. The paired adapter checks it again.

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
$pair = 'evaluation/corpus/paired.py'
$review = 'evaluation/corpus/evaluate_review.py'
$lock = '9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853'
$root = 'evaluation/corpus/data/validation/a2_7_1/heldout'
& $py -B $pair verify --lock $lock
if ($LASTEXITCODE) { throw 'Lock failed' }
& $py -B $review heldout --v4 --validate
if ($LASTEXITCODE) { throw 'Validation failed' }
$gold = & $py -B $review heldout --v4 --freeze
if ($LASTEXITCODE) { throw 'Freeze failed' }
$gold
Get-FileHash -Algorithm SHA256 -LiteralPath "$root/v4/frozen.json","$root/manifest.json","$root/v4/anchors.json"
~~~

Archive the printed digest and all three file hashes separately. Do not edit the V4 forms after freezing. If a valid snapshot already exists, restore $gold from the trusted record instead of freezing again.

## 3. Authorize explicitly

Only the independent custodian may do this. Confirm the actual reviewer credentials and complete reference sample first. Obtain the two approved hashes from the pre-annotation custody record. Enter the exact phrase AUTHORIZE PAIRED HELDOUT A2.7.12A only if authorized. No authorization file has been supplied.

~~~powershell
$auth = Read-Host 'New restricted authorization JSON path outside the repository'
if (Test-Path -LiteralPath $auth) { throw 'Choose a new file' }
$approval = [ordered]@{
  reviewer = Read-Host 'Actual authorizing evaluator name'
  qualification = Read-Host 'Actual professional qualification'
  review_date = Read-Host 'Actual authorization date YYYY-MM-DD'
  manifest_sha256 = (Read-Host 'Trusted split manifest SHA256').ToLowerInvariant()
  anchors_sha256 = (Read-Host 'Trusted V4 anchors SHA256').ToLowerInvariant()
  lock_sha256 = $lock
  reference_sha256 = $gold
  independent_references_complete = ((Read-Host 'All intended independent tasks complete? Type YES to attest') -ceq 'YES')
  verified_human_credentials = ((Read-Host 'Human credentials verified? Type YES to attest') -ceq 'YES')
  authorization = Read-Host 'Enter the authorization phrase'
}
[IO.File]::WriteAllText($auth, ($approval | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
~~~

## 4. Generate and adjudicate

~~~powershell
$bundle = & $py -B $pair export --lock $lock --authorization $auth --reference $gold
if ($LASTEXITCODE) { throw 'Export failed' }
$bundle
$out = "evaluation/corpus/data/validation/paired_2712a/$gold"
Invoke-Item -LiteralPath $out
~~~

Archive the bundle digest independently. Preserve bundle.json and both JSON predictions. Do not change the authorization file. Each adjudicator works only with the assigned version's JSON and CSV plus the frozen references and source evidence. Keep 2.6.1.csv and 2.7.11.csv separate. Never copy decisions between them. Preserve version, task ID and export hash. Fill every row with outcome (correct, incorrect, missing, uncertain or NA), evidence_mapping (correct, incorrect, uncertain or NA), rationale, reviewer, qualification and review_date. Record missing or unsupported endpoints explicitly. No outcome should be inferred from the other algorithm.

## 5. Score and archive

~~~powershell
& $py -B $pair score --lock $lock --authorization $auth --reference $gold --bundle $bundle
if ($LASTEXITCODE) { throw 'Scoring failed' }
Get-FileHash -Algorithm SHA256 -LiteralPath "$out/paired.json","$out/2.6.1.csv","$out/2.7.11.csv"
~~~

Archive the exact software environment, trusted pins, signed references, authorization, both predictions, version-specific adjudications, bundle and paired.json under evaluator-only access. Preserve original artifacts if a run stops. Existing exports and reports cannot be overwritten by these commands. Share only approved aggregates with developers. Do not use held-out outcomes to tune either implementation.
