# A2.3 offline test report

31 December 2026. Final focused run completed successfully with 29 tests in 6.024 seconds using the existing backend virtual environment.

    .\backend_fastapi\venv\Scripts\python.exe -B -m unittest discover -s evaluation/corpus -p test_pilot.py

[Test suite](../../corpus/test_pilot.py) uses generated synthetic Parquet rows and mock byte streams in temporary directories. The HTTPS connection constructor is patched to fail if used. Disk capacity is mocked for boundary tests. No legal documents, annual metadata downloads, OCR, embeddings or A1 experiments.

|Area|Checks|
|---|---|
|Document identity|Stable IDs across title changes, whitespace and repeated paragraph identity, missing metadata and date parsing|
|Selection|Seeded reproducibility, multiple domains, weak metadata, duplicate stems and aliases, candidate cap|
|Input integrity|Tampered URL, unsafe stem, source changes, persisted pilot scope, schema shapes, disabled source and reserve floor|
|Transfer safety|Known and unknown lengths, file limit, cumulative cap, simultaneous reservations, preflight and mid-transfer disk shortages, unsupported HEAD|
|Failures|403 stop, redirect refusal, invalid MIME and signature, partial transfer, connection interruption and bounded retry|
|Resume|Ledger charges after simulated abrupt interruption, staged file recovery, duplicate bytes, repeat execution and network-free dry runs|

Both CLIs also returned help successfully. Git ignore matching was checked against a hypothetical raw PDF. Tests inspect schema structure and runtime manifest keys. No general-purpose JSON Schema validator was installed. The staged recovery test simulates an interrupted rename. Power loss, real Windows process termination, real HTTP framing, public data accuracy, legal quality and model behavior remain untested.
