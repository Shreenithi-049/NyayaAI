# A2.8 • Pass 1 architecture

Batch A28-S01-01 lives under evaluation/corpus/data/expansion/pass_01/. The [adapter](../../corpus/expand_01.py) calls existing source identity, Parquet normalization, HTTPS response checks, A2.5 processing, blocked comparison, corrected revision and validation utilities. The [offline auditor](../../corpus/audit_01.py) reconciles outputs and seals the batch. [Tests](../../corpus/test_expand_01.py) cover isolation, stable IDs, capacity, transfer accounting, reserve, integrity and resume.

|Path inside batch|Purpose|
|---|---|
|metadata/selected.json and verified.json|Final ranked pool with original fields, source hashes, selection reasons and dry-run evidence|
|metadata/candidates.json and dry.json|Superseded first dry run, retained for reproducibility|
|ledger.json and logs/acquisition.json|Attempt reservations, final charges, timings, outcomes and stage sizes|
|raw/ and quarantine/|Immutable acquired PDFs and logical exclusion records pointing to those bytes|
|processed/ and validation/|Mapped A2.5 text and technical metrics with duplicate sketches|
|registry/citations.json|Isolated caption keys of admitted expansion documents only|
|enriched/ and manifests/enrichment.json|2.7.11 results and input/output checksums|
|manifests/handoff.json|Closure inventory and artifact hashes|

Single coordinator, two transfer workers, serialized validation. Reserve a whole 20 MiB attempt before dispatch. Bound a streamed response in memory and atomically place the PDF after a complete read. On interruption keep reserved charges, recover completed PDFs and isolate incomplete writes. JSON writes use the existing atomic writer. The accepted-count gate includes concurrent slots. Resume verifies stable input hashes. The closed batch refuses further execution. Run the following offline from repository root for verification.

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
& $py -B evaluation/corpus/audit_01.py
& $py -B -m unittest discover -s evaluation/corpus -p 'test_*.py'
~~~

The 140 original identities and 70 corrected development representations remain fixed. Only the expansion registry resolves new references. No protected evaluation material was opened. This adapter is pinned to the first selection and requires a new isolated identity and approved budget for any later pass.
