# PARTIALLY_VERIFIED

B0 configuration digest verified against the backup SHA256SUMS.json. Phase I snapshot digest b6efd81d2d55182e61ca48b8b497554810a83b4cdd5d843f705965165e87f1c0. All 10 BGE cache pins in the historical configuration matched. These include two snapshots. The stored vectors lack a per-row revision pin. No historical MiniLM weight pin established.

Provisional B1-P1-local-5617a9f6 chooses the complete cached BGE refs/main snapshot explicitly. Never mix it with the standalone safetensors alternative. BGE-M3 uses CLS pooling and normalization, 1,024 dimensions, sequence cap 8,192, 8,000-character input cap. MiniLM uses mean pooling and a Normalize module, 384 dimensions, sequence cap 256 and document input prefix 8,000 characters. CPU default float32 required at execution. Historical tensor runtime precision unverified. No inference.

- bge C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181 with weights [('pytorch_model.bin', 'b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38')]
- mini C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41 with weights [('model.safetensors', '53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db')]

See configuration/baseline.json for all weight, tokenizer and code digests, pooling and version pins. Configuration fingerprint 3ff126d1876d20d04b027521e51c501374c6797bf286ea80362664066b554b6b.
