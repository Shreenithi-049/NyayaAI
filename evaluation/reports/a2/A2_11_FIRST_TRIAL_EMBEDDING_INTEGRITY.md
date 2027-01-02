# First trial integrity

Read-only SQLite with query_only enabled. Application ID 21101 and sealed schema 4e5780c6472778e29188ccffbb5f513e1609643e7bcab92429fbfd5143545f9d match. PRAGMA integrity_check returned ok and foreign_key_check returned no rows. The original empty database digest applies only before ingestion.

One completed expansion judgment, stable ID sc-912e4bcda43dd7090900f0f7d0a19d47f72f45c0cabd03979f20c56d4eab64a5. Re-extracted the eight-page PDF and reproduced the sealed body f2f168aa970cc4026f10a0debbdba94189831154b02c3c80d5439eef416699a4, three 6,000-character windows (500 overlap, final window shorter), page spans, inventory provenance, provider key and URL. Eligibility remains conditional research only. No protected payloads inspected.

Configuration SHA-256 3ff126d1876d20d04b027521e51c501374c6797bf286ea80362664066b554b6b. The sealed runner requires BAAI/bge-m3 on CPU with first parameter torch.float32 and requests normalized output. Stored JSON numbers do not independently attest hardware or tensor dtype. Both local snapshot inventories, historical BGE pins and package versions matched. MiniLM document vector has 384 finite components, norm 1.0000000261, stored JSON SHA-256 f58ec61bf3efa250a64009665ce46dfbaf8d62cab6c19652e4edd123dc7b03d1. No separate stored MiniLM digest.

All 3,072 BGE components finite, all norms within 1e-5 of unity. Recomputed content, stable chunk, embedding and vector hashes. Offsets are half-open. Each indexed_at falls between the prior event and its corresponding post-commit BGE event.

## Chunk 0

- Characters [0, 6000) and norm 1.0000000489
- Stable ID ef94848b8ecdbaf64285ba6ebf11033c1d03a39b92ff12a84e0ae97ad5d5da75
- Content a66fad9ad592744d53f31acd4ce7ed5c361cf63404b068f4e52fb5b8e8f58e34
- Embedding 75b6f1efa0d6059d7b7733ddbeefa291f755cd5dd43ce51fbf95c9812e6caa76
- Vector 41f338088def19bd0a280f1fc92c699ff6eed6995d05410f799e24b0d7b476f6
- Indexed at 1798874630.4337187 Unix seconds

## Chunk 1

- Characters [5500, 11500) and norm 1.0000000488
- Stable ID fe88ef2a9205205aa6c213425acb520ade700490eb1d43a719efa9bda6ac0426
- Content 2da9d42f96f345cf15d74e73bf9b9586b60682959c9f5cbb07ae238a4827c406
- Embedding 57bae81160cc204253f111f924a20369a61ef8c6c72651a23cdf68ad652bc35f
- Vector d908d7f85dd138540cacf179ff55d4e0e8fdc3c2f7db8d1158746187c478163c
- Indexed at 1798874646.0085945 Unix seconds

## Chunk 2

- Characters [11000, 16264) and norm 1.0000000383
- Stable ID 755e460e82dd184e1e1ceb1dcf8591e2e75d80d1cd8197b6fbb9a950f612af85
- Content c5837c1fda0897664f9283f672100968431c128a6f683b32e3be83a5f2fbd625
- Embedding fe5f60e212119ef755fb10bb71cf2d2bf555a2162865118251cda0b8bd3706ba
- Vector 0dc9ed83c4554ff1534f4df5e143983d6d450ce21ce68469ccf7eb58a083c231
- Indexed at 1798874658.959416 Unix seconds

SQLite holds the checkpoint. runner.lock.db coordinates writers. Unique document, source, PDF, body, chunk, embedding and document/index/model keys prevent repeats. Each chunk update requires a null vector and exactly one changed row. Chunk zero matches the document copy. MiniLM and completed status commit together after validation. No crash simulation performed.

The scoped protected-state comparison covers production, the Phase I backup database, B0 checksum manifest and application/module metadata. B0 snapshot and configuration matched. A2.10 through A2.8 checks cover sealed references and nested manifests. Protected partition assurance relies on exclusion and metadata, without a payload or entire backup-tree audit. Historical B0 equivalence remains partially verified because rows lack revision pins and historical MiniLM weights are unconfirmed.

## Verified artifact SHA-256 values

Repository-relative unless absolute. Local snapshot inventories exclude README.md per runner.

~~~
62261373e6b942f7bd174221c42b8cb4d4a7376cf547ec844226d8bf87775199  evaluation/corpus/data/retrieval/b1/manifests/handoff.json
3e2e61b230c570c1990c51618b806919cedb6468e0b7fd82a2869b364f273b84  evaluation/corpus/data/retrieval/b1/manifests/handoff.sha256
1da0f581f05154d858eeb5b171e4e4bb865ce1685098d042dbd4a98ea98050b4  evaluation/corpus/data/retrieval/b1/database/b1.sqlite
ba53ca8a03e665d4619325e5f43794ec66419a23a67538f46dc0897c5c856026  evaluation/corpus/data/retrieval/b1/logs/events.jsonl
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  evaluation/corpus/data/retrieval/b1/checkpoints/runner.lock.db
d1a364034b88201482af444a2d5ba565cadcc41cffa8269bd3fd5387d0f6f750  evaluation/corpus/data/expansion/pass_02/batch_05/raw/sc-912e4bcda43dd7090900f0f7d0a19d47f72f45c0cabd03979f20c56d4eab64a5.pdf
b6efd81d2d55182e61ca48b8b497554810a83b4cdd5d843f705965165e87f1c0  evaluation/snapshots/phase1_baseline.db
df26d0918c473393cf0ed0203004f62c71e7ed21946320a3552ab6d08079be50  evaluation/corpus/data/expansion/pass_02/protected.json
fb2385a3863514583fa848b7e1ee9fe2550529d61af91d09787aa64ca855dc63  evaluation/reports/a2/A2_11_FIRST_TRIAL_RESOURCE_METRICS.csv
79d65728015498f01c80133e3b3666319c379115a5174ec99f6d6b8e510d0cb4  evaluation/corpus/b1.py
56d28f059be422e79f02a6576abb97857485c626c62f3ab160f202a518ed7b60  evaluation/corpus/b1_retrieval.py
9cb1dd0718671f9ab94ed3192849093651c7f3791903b4aad2bde25edb189500  evaluation/corpus/data/expansion/pass_02/final/handoff.json
f49f7a1c848d0ff7c9c1772da41ab49d83811ce60e53afbc79b73c6862b5089c  evaluation/corpus/data/retrieval/b1/configuration/baseline.json
8103b679d213d948ba1b8c09d8194b7a69e2ab89600331694d5e9fd8e565fe89  evaluation/corpus/data/retrieval/b1/pilot/selection.json
8268fb1d70364c395cf2e3aa03c8be49a68924b3b8c31321b458509a8503b323  evaluation/corpus/data/retrieval/b1/validation/audit.json
4d64cd0fc3956e2640ef9c9a5dec78f1822aa045d6843f9d0e04a894109215b4  evaluation/corpus/data/scalability/a2_10/handoff.json
c68e87030f90e4c0cbbbec081b5e47b30cb0f50fc98c7caffada6ae9835c2494  evaluation/corpus/data/statutes/pass_02/handoff.json
62907cd1b4a34421afafe4f50fa17a372d0f5bfc730a3b90df21564ae1ce109a  evaluation/corpus/prepare_b1.py
7a2773544cddf6c95d4517b755faac6ec06fba81811a2d3b2d6885fc470b4da2  evaluation/corpus/scalability.py
4ea5eb17695e1eb607034327c325287eb767f1ef34fd810246f9d910b768dfe4  evaluation/corpus/test_b1.py
ea8ac9cd3a27d13ac04bd80e1a6bfda05e712a61a79c0421aa3ce541bf14506d  evaluation/metrics/PHASE1_BASELINE_CONFIGURATION.json
f46c638da92e002690986efc9c8270b174f818bc3af62f575b87b1f87929503a  evaluation/reports/a2/A2_11_B1_ELIGIBILITY_INVENTORY.csv
1662903537f532686092757755cc3ad8d2044bdec8602de5149837b6851a7416  evaluation/reports/a2/A2_11_B1_ELIGIBILITY_REPORT.md
c0d31c45398f9cb2d322ac065320ce8b743522d0a2d6a6555447500e948968d4  evaluation/reports/a2/A2_11_BASELINE_CHECKPOINT_PROVENANCE.md
70597ad6deb227cabb4a49691bf09b17249678ca2095625b069856b0098db6eb  evaluation/reports/a2/A2_11_BASELINE_RETRIEVAL_ADAPTER_REPORT.md
c0e7db9b46546cc2f1f088aeae8c5378554c01452fa1aa760499984981001ce7  evaluation/reports/a2/A2_11_EMBEDDING_PILOT_PLAN.md
3f222b85a30b210f18cc13ab7b484739703f8f5b1a82a354fbc7bb98f6ea9a9d  evaluation/reports/a2/A2_11_EMBEDDING_RUNNER_DESIGN.md
9abb43a2e6c3801431455ac1c2c221b8596eb82dc151fc1e5bef781ee79356fd  evaluation/reports/a2/A2_11_EXPERIMENTAL_COMPARABILITY_REPORT.md
a0d945496fbfb3d1ee6ca993c82b4026c1296204313c8fcb7b782c8d634846c5  evaluation/reports/a2/A2_11_INCREMENTAL_INGESTION_REPORT.md
6006573b2af9e6ebc0b42dc24643647d5cd2dc2b097f522a0afc4554e3f51666  evaluation/reports/a2/A2_11_ISOLATED_DATABASE_ARCHITECTURE.md
3de9efd8074d49f3cbb2fd3926237fde8ae5228e9fda2819e920fe280b47e290  evaluation/reports/a2/A2_11_PASS_01_CLOSURE.md
c64edc872dbe38937d0b32b706eca41c4831e3512bac92fd4f14d62825c7bc19  evaluation/reports/a2/A2_11_PASS_01_REGRESSION_REPORT.md
28251e9e1438d662bd0df3bf3f2b3d1f8dfdc8dff7c7dbadac66a46d8a6ef270  evaluation/reports/a2/A2_11_PASS_02_HANDOFF_INSTRUCTIONS.md
dd90e59bcda6b027de85ea0a63505a7e56933ac0571de473d70a325b1afd515d  evaluation/reports/a2/A2_11_RUNTIME_RESOURCE_SAFEGUARDS.md
e1d9c382b160deca6b6d47a61bc5a9edb21aa70d2903fc414697d3a3325e01dc  evaluation/reports/a2/A2_11_STATUTORY_AND_CITATION_INTEGRATION_PLAN.md
ad5418283fefd224356cb8ba2ef0b1dfd63d27a550fce86d31e7eafcfa4e68c0  evaluation/reports/a2/A2_2_LICENCE_AND_USAGE_MATRIX.csv
e908f9315022f85faf985bdb582deaa6484c78100bcc8b0bc342806b356ee794  evaluation/reports/a2/A2_8_CONSOLIDATED_CORPUS_INVENTORY.csv
cfc99a9f2d66473bb5b3dc7d8705f6f76e6a0deec349819711603ace3d5dd220  C:\Users\hp\Project_separate\NyayaAI_Backups\B0_Experimental_Baseline_2026_12_31_110048\SHA256SUMS.json
ee75a33c8763834b33350b659ee4029e073dc1eb0d9629ce9f6f8b1fe5cdb74b  C:\Users\hp\Project_separate\NyayaAI_Backups\Baseline_2026_12_27\Project_source\backend_fastapi\nyayaai.db
ee75a33c8763834b33350b659ee4029e073dc1eb0d9629ce9f6f8b1fe5cdb74b  C:\Users\hp\Project_separate\Nyayaai-legal-search-engine\backend_fastapi\nyayaai.db
e54c164a07274f2eb45bb724f54a79d1efcc90c41573887cd9a29aeee0597352  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\1_Pooling\config.json
26159e7ad065073448460117eb24b7a4572f6f4e78eadff65dc0a11c052449fa  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\config.json
1eef72430e7194a1e59680e635aed81ffa083f05668dbc5bb1c56c04c0999c38  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\config_sentence_transformers.json
84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\modules.json
b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\pytorch_model.bin
eb9b44b13c0f52a3b3685c3b1cbdea1ba8b04bea123b98f61610048940776eb1  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\sentence_bert_config.json
cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\sentencepiece.bpe.model
8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\special_tokens_map.json
21106b6d7dab2952c1d496fb21d5dc9db75c28ed361a05f5020bbba27810dd08  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\tokenizer.json
a62b2b6784f990259fddef5f16388693a8043be4f69179e6a5257eeb3f9abac4  C:\Users\hp\.cache\huggingface\hub\models--BAAI--bge-m3\snapshots\5617a9f61b028005a4858fdac845db406aefb181\tokenizer_config.json
4be450dde3b0273bb9787637cfbd28fe04a7ba6ab9d36ac48e92b11e350ffc23  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\1_Pooling\config.json
953f9c0d463486b10a6871cc2fd59f223b2c70184f49815e7efbcab5d8908b41  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\config.json
061ca9d39661d6c6d6de5ba27f79a1cd5770ea247f8d46412a68a498dc5ac9f3  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\config_sentence_transformers.json
53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\model.safetensors
84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\modules.json
fc1993fde0a95c24ec6c022539d41cf6e2f7c9721e5415d6fb6897472a9cd4b7  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\sentence_bert_config.json
303df45a03609e4ead04bc3dc1536d0ab19b5358db685b6f3da123d05ec200e3  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\special_tokens_map.json
be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\tokenizer.json
acb92769e8195aabd29b7b2137a9e6d6e25c476a4f15aa4355c233426c61576b  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\tokenizer_config.json
07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3  C:\Users\hp\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41\vocab.txt
~~~
