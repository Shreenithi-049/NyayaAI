# Offline checks

191 tests passed. All 173 prior tests and 18 new synthetic infrastructure tests. Repeat with backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py". The empty schema, read-only routing, original ranking and provenance result path were tested without inference.

A2.10, A2.9 and A2.8 handoffs, nested seals and algorithm lock verified. B0 configuration and snapshot compared against pinned digests. Production DB, Phase I backup DB and B0 checksum manifest matched scoped checks. Application and module metadata inventories and pinned model files rechecked. Protected partitions preserved by exclusion and authorized manifest checks. No full backup-tree or held-out content verification claimed.
