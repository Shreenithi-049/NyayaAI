# Development protocol

The 36 rows are 12 new parallel concepts. Each has en, ta and hi. AI drafts have no independent translation verification. Known source IDs identify available records only. Join exports to the query inventory by query_id. expected_offline is an allowed status set. A no_match can pass a handling check. Coverage is five English judgments, 47 BGE chunks, five MiniLM vectors and two separate reference registries.

~~~powershell
& .\backend_fastapi\venv\Scripts\python.exe -B evaluation/corpus/a2_eval.py --mode offline --corpus pilot5 --top-k 3
~~~

Offline runs use the unified interface. Explicit literal slots must occur in the query. Statute and case identifiers remain unchanged. The outside and insufficient cases prescribe court and minimum-size constraints. Non-English capacity checks use inventory metadata directly. Free text goes to the existing lexical route. No silent translation or inference.

The CLI emits canonical JSON on stdout. Timings vary. IDs, status and configuration serialization are deterministic. Fingerprint 6b0af35281458952be8930aba453c89e115c37f65d2550551e3054c13bd490b7 binds runner, dataset, pilot release, algorithm, coverage, mode and cutoff. The smoke CSV records ordered IDs, scores and passage SHA-256 values. A blank duration means the stage did not run. Exceptions remain query-level failures. Query inference is a separate dense-only experiment. Comprehensive scoring is gated.
