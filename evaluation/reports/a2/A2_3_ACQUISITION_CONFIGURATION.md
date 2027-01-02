# A2.3 acquisition configuration

Use [policy.json](../../corpus/policy.json) or pass --config PATH to both commands. Policy changes require a new offline selection manifest. Keep the same pilot ledger across invocations.

|Key|Default|Control|
|---|---:|---|
|source / language|S01 / english|Only the public Supreme Court English route is implemented.|
|years|[2024]|Initial local metadata input matching the verified example.|
|accepted_target|100|Future accepted goal and default upper bound per invocation. Acceptance is a separate review process.|
|max_candidates|200|Selection ceiling and cumulative distinct pilot ledger entries, including failures.|
|total_bytes|262144000|250 MiB pilot PDF body budget, including failed attempts and duplicates.|
|file_bytes|20971520|20 MiB per attempt.|
|reserve_bytes|8589934592|8 GiB mandatory minimum, may increase.|
|workers|2|Maximum simultaneous workers.|
|timeout_seconds|60|Socket timeout and elapsed stream check between reads.|
|retries|2|Additional attempts for specified transient errors.|
|seed / explore_percent|20261231 / 10|Deterministic sampling and share reserved for weak evidence.|
|domains|8 rules|Positive target weights and phrase lists.|

## Commands from repository root in Windows PowerShell

These commands are for future authorized work. First supply the local metadata input at evaluation/corpus/data/metadata/parquet/year=2024/metadata.parquet. No network metadata fetcher runs here.

    $py = '.\backend_fastapi\venv\Scripts\python.exe'
    & $py -B evaluation/corpus/select_candidates.py --dry-run
    & $py -B evaluation/corpus/select_candidates.py --execute
    & $py -B evaluation/corpus/acquire.py --dry-run --limit 10
    & $py -B evaluation/corpus/acquire.py --execute --limit 10

Selection --execute only publishes manifests. Acquisition --execute is the only command enabling PDF requests. Repeat it only after reviewing the previous batch and remaining target. --limit bounds candidates per invocation. Both CLIs default to dry run. Dry acquisition requires previously generated manifests and checks source hashes and disk headroom. Its candidate count is an estimate before HEAD, identity reconciliation and in-flight reservations.

## Enforcement

* Exact public HTTPS path reconstruction using an allowlisted stem and hash-only local filenames. No automatic auth, credentials, paid endpoints, High Court routes, cookies or redirects. HEAD 405/501 permits a bounded GET. Redirects, 401, 403, 407, 429 and 451 block the batch. Do not resume other work until access conditions are checked. Permanent outcomes stay recorded.
* A process lock and shared thread lock serialize ledger updates. A worker reserves the announced size or the lesser of the file cap and remaining total before GET. HTTP body reads are bounded by remaining bytes. An unknown-length stream reaching its exact cap without proven EOF fails conservatively. Declared oversize responses are refused. Unexpected transport failures can charge the entire reservation. Headers and protocol overhead are outside the PDF budget.
* Check actual output volume free space, outstanding reservations and an additional 4 MiB margin before and during writes. This is conservative while partial files consume space. Recheck capacity after unrelated disk activity. No process can prevent concurrent external writes.
* Require PDF or binary content type on GET, PDF signature and EOF marker. Compute SHA256 while writing an exclusive .part file. Flush, sync, record STAGED then atomically rename within raw. Verify prior hashes on resume. Retain the charge from interrupted work. Remove incomplete pilot parts on recovery and retry only within allowance. Transient HTTP 408, 500, 502, 503 and 504, truncated transfers and selected connection failures use bounded backoff. Deferred candidates may be revisited when capacity becomes available. Keep blocked and failed records for investigation. No automated cleanup of existing datasets.
