# Offline verification

Passed. Ran 135 tests in 7.038s. Original 120 plus 15 Pass 2 tests covering limits, isolation, resume, failed gates, identities, manifest drift, lock and derived links.

`backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py"`

Batch 01 offline audit passed. Rechecked A2.7 handoff 11b237f4fb427ff9cc4f297368011120b391f7f338caec343b8d4c16e79da74f, Batch 01 dcd2c34084e2dc721511db3b31e40ba2453052f25f2bef9b703abf7c1cb9018f, their pinned artifacts and algorithm lock 9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853. Pilot checks rely on authorized handoff hashes. No protected evaluation payloads reopened.

Unchanged against pre-run fingerprints for the B0 checksum manifest, Phase I backup database and production database (SHA-256), application directories and model inventory (paths, lengths and modification times). These are scoped preservation checks, not a rehash of entire backup trees.
