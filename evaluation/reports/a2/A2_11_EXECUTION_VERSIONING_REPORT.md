# Execution release 2

Original Pass 1 runner and configuration remain in place under their original content pins. Their hashes were inventoried before implementation. No original file was edited. Integrity is checksum enforced, without changing filesystem permissions. The new CLI checks the independent release pin, its own file hash and original sealed input chain. Keep exact file bytes including line endings. Historical logs stay in place.

Algorithm fingerprint 3ff126d1876d20d04b027521e51c501374c6797bf286ea80362664066b554b6b. Variant B1-P1-local-5617a9f6, BGE-M3 revision 5617a9f61b028005a4858fdac845db406aefb181. Infrastructure fingerprint is the v2 runner SHA-256. The JSON records the verified pilot snapshot for offline use. No schema change. The v2 read-only pilot check accepted all 47 existing vectors and five document vectors.

~~~
62261373e6b942f7bd174221c42b8cb4d4a7376cf547ec844226d8bf87775199  evaluation/corpus/data/retrieval/b1/manifests/handoff.json
3e2e61b230c570c1990c51618b806919cedb6468e0b7fd82a2869b364f273b84  evaluation/corpus/data/retrieval/b1/manifests/handoff.sha256
79d65728015498f01c80133e3b3666319c379115a5174ec99f6d6b8e510d0cb4  evaluation/corpus/b1.py
f49f7a1c848d0ff7c9c1772da41ab49d83811ce60e53afbc79b73c6862b5089c  evaluation/corpus/data/retrieval/b1/configuration/baseline.json
44a63f07ba351b70913e611126c29790fb557c8cb7febb9b16ade1d562e3eccc  evaluation/corpus/b1_v2.py
24153eef17486d4f8847cb9c1b522b7e2615d67fb18d3a33edebe1b4a6ae7ec1  evaluation/corpus/test_b1_v2.py
e5ebb811beaa071a869079ecdb2381d6dafab365beeeb0accae22c2387903f05  evaluation/reports/a2/A2_11_EXECUTION_V2.json
63ffc52c4cf861c9cf2def7c30722e8fcc0ee65df9e35a856e130894d9347fe2  evaluation/reports/a2/A2_11_EXECUTION_V2.sha256
~~~
