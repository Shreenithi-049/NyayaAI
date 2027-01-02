# Future query-only window

Requires separate approval. Run from the repository root after checking A2_12_HANDOFF.json against its trusted digest. Do not run during offline closure.

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
& $py -B evaluation/corpus/a2_eval.py --mode query --corpus pilot5 --top-k 3 --limit 12 --authorization B1-P1-local-5617a9f6-A2.12-query-only
~~~

The limit selects the first 1 to 12 free-text inputs in file order. Use multiples of three for parallel groups. K ranges from 1 to 5. No arbitrary input file is accepted. V2 checks installed file hashes, acquires the writer lock through the CLI and loads the local CPU float32 BGE snapshot once. The original no-plan dense search ranks the strongest compatible chunk per document. No MiniLM or document encoding. This is separate from full hybrid retrieval.

Keep at least 6 GiB available RAM at startup, 2 GiB during work and 8 GiB free disk plus the 128 MiB margin. Avoid suspension. Preserve stdout JSON and exit code. Check load_error, per-row errors, inference_s, retrieval_s and returned IDs. Monitor events go to the V2 log. An in-flight native call may delay a stop. Review failures before retrying. No relevance judgments are supplied.
