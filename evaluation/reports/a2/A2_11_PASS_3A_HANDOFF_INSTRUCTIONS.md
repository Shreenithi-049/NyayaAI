# Pass 3A offline handoff

Use evaluation/reports/a2/A2_11_EXECUTION_V2.json with SHA-256 e5ebb811beaa071a869079ecdb2381d6dafab365beeeb0accae22c2387903f05. Verify runner, original handoff, database and log hashes against the release before integration. From repository root the read-only check is

~~~powershell
backend_fastapi/venv/Scripts/python.exe -B evaluation/corpus/b1_v2.py --db evaluation/corpus/data/retrieval/b1/database/b1.sqlite --stage pilot --docs 5 --chunks 50 --batch 1 --pin e5ebb811beaa071a869079ecdb2381d6dafab365beeeb0accae22c2387903f05 --dry-run
~~~

Use the five verified judgments for offline unified retrieval integration. Develop batch scheduling and recovery with synthetic data. Review awake execution windows, storage limits and new telemetry before seeking separate execution authorization. Stop on drift. No bulk, new inference, production changes, held-out access or A3 transition authorized.
