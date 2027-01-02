# Five-document pilot

**TRIAL_PASSED_READY_FOR_PILOT**

Proceed only with separate pilot authorization and unchanged conditional research scope. No pilot was executed. The sealed selection contains 3, 6, 24, 6 and 8 chunks. Read-only ingest returned False for the existing judgment and inspect_doc returned no pending rows. The runner skips its BGE loop and existing MiniLM vector. Three stored chunks count against 50, leaving capacity 47 for 44 new chunks. Expect 5 completed documents and 47 total chunks with 3 capacity unused. Stop on drift, quarantine or a resource guard.

The pilot gate checks pending BGE rows but can admit a partial judgment missing MiniLM. The later MiniLM loop can repair that state. The actual checkpoint is complete. The vector validator bounds components without enforcing unit norm, so norms were checked independently. The monitor starts before stage logging and lacks a run ID. Individual commit and tokenization timers are absent. No blocking fault observed.

Keep batch 1, CPU float32, 6 GiB available before execution and BGE load, 2 GiB runtime floor, 2.5 GiB before MiniLM, 8 GiB disk reserve plus 128 MiB free margin and database plus sidecars below 128 MiB. Prior RAM failures remain relevant. Pilot maxima reach 1,701 tokens versus 1,449 here. Recheck live resources at execution. No full run authorized.

## Existing PowerShell command from repository root

Confirm the sidecar still equals 62261373e6b942f7bd174221c42b8cb4d4a7376cf547ec844226d8bf87775199 before use.

~~~powershell
$python = 'backend_fastapi/venv/Scripts/python.exe'
$runner = 'evaluation/corpus/b1.py'
$db = 'evaluation/corpus/data/retrieval/b1/database/b1.sqlite'
$pin = (Get-Content -Raw 'evaluation/corpus/data/retrieval/b1/manifests/handoff.sha256').Trim()
& $python -B $runner --db $db --pin $pin --stage pilot --docs 5 --chunks 50 --batch 1 --authorization B1-P1-local-5617a9f6-pilot --execute
~~~
