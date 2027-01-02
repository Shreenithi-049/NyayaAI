# Pilot integrity verified

Read-only SQLite application ID 21101, schema 4e5780c6472778e29188ccffbb5f513e1609643e7bcab92429fbfd5143545f9d, integrity_check ok and zero foreign_key_check rows. Five unique selected expansion IDs, all completed. Exactly 47 BGE-M3 vectors of dimension 1024 and five MiniLM vectors of dimension 384. No extra, missing, duplicated, partial or orphan records. Four new judgments contributed 44 chunks. Batch 1. All values numeric and finite, absolute L2 norm error below 0.00001.

Reproduced PDF hashes, cleaned bodies, windows, page mappings, inventory provenance, URL, provider key, eligibility, configuration, chunk/content/embedding identities, BGE JSON hashes and chunk-zero copies. Each indexed_at falls between the preceding event and corresponding post-commit event. MiniLM has no dedicated database digest. The table records current hashes. SQLite proves final alignment, without a historical transaction trace.

The trial log prefix matches its prior SHA-256. All three prior BGE hashes and indexed_at values and the MiniLM hash match A2_11_FIRST_TRIAL_EMBEDDING_INTEGRITY.md. No pilot calls for the first ID. This supports reuse. The empty and trial database hashes describe earlier states.

|Stable ID|Chunks|PDF SHA-256|MiniLM JSON SHA-256|
|---|---:|---|---|
|sc-912e4bcda43dd7090900f0f7d0a19d47f72f45c0cabd03979f20c56d4eab64a5|3|d1a364034b88201482af444a2d5ba565cadcc41cffa8269bd3fd5387d0f6f750|f58ec61bf3efa250a64009665ce46dfbaf8d62cab6c19652e4edd123dc7b03d1|
|sc-780eec115c18e4387cb4d944bc586295feb579011a2d22da54a6e005e3b4dbec|6|97f5976318a429a9541c4ce9c5ddfd890a7982f3f511d6eb156fbc434945aa5a|3136b4195f4048f28af3fc2b415d591c4ace207406a33030c724eb217ee0ff73|
|sc-e067ca7cb62b8425d29ee0b354e57e2b4671cf38649aaff19e9ef5373647c21b|24|6bc46b22d83eea0e919e00dd7c10dbe97be8674f4c1f90e7f9a079778afdd189|e644e85396cef404fbf9cacf570fa877c4b3558109353cc6cc9616c9bb5ebdf8|
|sc-5568e55b5e17916c1afc2824cb61f1a3bca40354b3d2e157899c7f0d3d385165|6|6a237bf366d929fc4d1acfc06d9ee4f77de79ceada539c02bc4fdaafb56e1b62|4e33193f94d0a7b59a6d7bd117612705b59440b8312ee26765c64bb6aa48538e|
|sc-bb38e729da7328ac527a711bdfb5970bc83bbbafb7b84b64615bd2d40315efff|8|13f50390772989aefa40fcf3e8af3593420227a7f01acb0f1ff4ed0ba0a6cc77|3078d9dfe65f072223a7783cff8d4b480dc3c0b30b01b30959fad109177bbbb3|

Pass 1 references, config sources, package versions and both local model file inventories excluding README.md matched. Rechecked prior artifact list except mutable database and log. Production and Phase I backup database, B0 manifest, snapshot, configuration and protected application/module metadata matched. A2.10 references (42), A2.9 final (33), statutory pilot (61) and expansion (74) checks passed. Evaluation preservation rests on exclusion and authorized manifest checks. No held-out payload or complete backup-tree audit. Historical B0 checkpoint equivalence remains partially verified. No legal accuracy assessment.

Database 2,129,920 bytes. SHA-256 inventory

~~~
62261373e6b942f7bd174221c42b8cb4d4a7376cf547ec844226d8bf87775199  evaluation/corpus/data/retrieval/b1/manifests/handoff.json
3e2e61b230c570c1990c51618b806919cedb6468e0b7fd82a2869b364f273b84  evaluation/corpus/data/retrieval/b1/manifests/handoff.sha256
79d65728015498f01c80133e3b3666319c379115a5174ec99f6d6b8e510d0cb4  evaluation/corpus/b1.py
f49f7a1c848d0ff7c9c1772da41ab49d83811ce60e53afbc79b73c6862b5089c  evaluation/corpus/data/retrieval/b1/configuration/baseline.json
8103b679d213d948ba1b8c09d8194b7a69e2ab89600331694d5e9fd8e565fe89  evaluation/corpus/data/retrieval/b1/pilot/selection.json
f46c638da92e002690986efc9c8270b174f818bc3af62f575b87b1f87929503a  evaluation/reports/a2/A2_11_B1_ELIGIBILITY_INVENTORY.csv
69fe507b5ac8f2d93ada7a7323efe130681f4a2b52b03a8a485f61ea7fd5f13a  evaluation/corpus/data/retrieval/b1/database/b1.sqlite
7436ff453f60f98f3d209067a60502bf6d087af422ef0373d14c9dfd0050badf  evaluation/corpus/data/retrieval/b1/logs/events.jsonl
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  evaluation/corpus/data/retrieval/b1/checkpoints/runner.lock.db
df26d0918c473393cf0ed0203004f62c71e7ed21946320a3552ab6d08079be50  evaluation/corpus/data/expansion/pass_02/protected.json
b6efd81d2d55182e61ca48b8b497554810a83b4cdd5d843f705965165e87f1c0  evaluation/snapshots/phase1_baseline.db
ee75a33c8763834b33350b659ee4029e073dc1eb0d9629ce9f6f8b1fe5cdb74b  backend_fastapi/nyayaai.db
~~~
