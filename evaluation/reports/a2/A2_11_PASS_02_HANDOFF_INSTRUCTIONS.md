# Later authorized use only

From repository root pin the handoff hash supplied separately. Confirm at least 6 GiB available RAM and 8 GiB disk reserve plus 128 MiB. Check rights, local model revision choice, stage authorization and DB path. No execution under this Pass 1 request.

~~~powershell
$python = 'backend_fastapi/venv/Scripts/python.exe'
$runner = 'evaluation/corpus/b1.py'
$db = 'evaluation/corpus/data/retrieval/b1/database/b1.sqlite'
$pin = (Get-Content -Raw 'evaluation/corpus/data/retrieval/b1/manifests/handoff.sha256').Trim()
& $python -B $runner --db $db --pin $pin --dry-run
# Only after explicit trial approval
& $python -B $runner --db $db --pin $pin --stage trial --docs 1 --chunks 10 --batch 1 --authorization B1-P1-local-5617a9f6-trial --execute
# Only after trial review and separate five-document approval
& $python -B $runner --db $db --pin $pin --stage pilot --docs 5 --chunks 50 --batch 1 --authorization B1-P1-local-5617a9f6-pilot --execute
~~~

Inspect logs and verified checkpoints after each stage. Confirm loading time, peak memory, available RAM, tokens, throughput, disk growth, vector validity, replay, completion and query feasibility. Do not authorize a larger run from these results alone.
