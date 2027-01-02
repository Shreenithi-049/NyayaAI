# A2.8 • Controlled entry instructions

**Handoff only. A2.8 has not started.** Permitted future scope is isolated acquisition, technical processing and provisional research-corpus preparation. This handoff confers no publication, production or legal acceptance authority.

## Verify before use

From the repository root compare the first digest with the closing checksum held separately. Stop on any mismatch.

~~~powershell
$h = 'evaluation/corpus/data/validation/a2_7_13/handoff.json'
Get-FileHash -Algorithm SHA256 -LiteralPath $h
$py = '.\backend_fastapi\venv\Scripts\python.exe'
& $py -B evaluation/corpus/paired.py verify --lock 9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853
if ($LASTEXITCODE) { throw 'Lock verification failed' }
$handoff = Get-Content -Raw -Encoding UTF8 -LiteralPath $h | ConvertFrom-Json
foreach ($item in $handoff.artifacts) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $item.path).Hash -ne $item.sha256) {
        throw "Artifact mismatch $($item.path)"
    }
}
~~~

These commands verify shared commitments and development artifacts. Do not inspect or release held-out payloads. The pilot identity and per-file checksum index is the original pilot_handoff.json documents array. Join A2.5 and A2.6 documents by ID. The release manifest covers only the overlapping 70 development IDs. Never concatenate the release as new judgments.

## Expansion controls

1. Assign a new expansion corpus ID, source snapshots, seed, configuration, ledger, output directory and citation registry. Do not write into pilot or evaluation paths. Keep all 140 pilot identities and both 70-document partitions fixed. No expansion item may enter the paired registry or reference set. Use custodian-mediated identity checks for protected overlap.
2. Consult the [registry](A2_2_SOURCE_REGISTRY.csv) and [recorded pilot policy](../../corpus/policy.json). S01 attribution and CC BY 4.0 terms do not settle individual publication restrictions, privacy or third-party rights. Record source URL, publisher, licence, attribution, restrictions, original language, acquisition time and checksums. Defer sources with unresolved access or usage rights. No bypass or paid access.
3. Preserve the 8 GiB reserve before and during every write, including temporary files. Recheck free space and separate approved acquisition limits at start. Pilot history consumed 141 attempts and charged 31,780,342 bytes including a failed reservation. Neither unused pilot allowance nor this handoff grants an expansion budget.
4. Plan broader legal and language coverage. Commercial history is a sampling attribute only. Include public, criminal, civil, family, labour, property, environmental and other eligible legal subjects. Track underrepresented labels, court, language, date and origin. English-only diagnostics cannot establish Tamil or Hindi performance.
5. Apply exact PDF and normalized-text checks, stable source and court identifiers, docket, title and date comparisons, then blocked near-duplicate detection using [dedup.py](../../corpus/dedup.py). Review potential translations and separate orders. Never merge or discard on similarity alone.
6. Use locked 2.7.11 rules against separate expansion inputs. The current [runner](../../corpus/run_2711.py) is pinned to pilot partitions. A future isolated adapter must supply compatible text, metadata and an expansion-only registry without changing locked files. Never repurpose the custodian option for expansion. Keep warnings and evidence anchors. Leave legal status pending and eligibility false.
7. Carry the [deferred register](A2_7_DEFERRED_WORK_REGISTER.csv) forward. A2(II) independent evaluation depends on reviewer availability. Only the independent custodian may follow the [evaluation procedure](A2_7_INDEPENDENT_EVALUATOR_INSTRUCTIONS.md). No production import, indexing, embedding, model training or automatic acceptance.
