# CORE_INTEGRATION_COMPLETE_BULK_EMBEDDING_PENDING

Pass 3(A) and Pass 4 close conditionally. All 212 offline tests passed. Bulk processing remains deferred to A2(II). Full B1 completion and accuracy improvement remain unestablished.

|Scope|Verified state|
|---|---|
|Research inventory|1,000 preserved, 860 expansion and 140 excluded original records|
|Additional eligible|548 with 4,882 expected chunks|
|Runnable after mapping|547 with 4,863 chunks, one quarantine with 19|
|Embedded|5 completed judgments, 47 BGE-M3 and 5 MiniLM vectors|
|Lexical and metadata judgment search|5 pilot judgments|
|Dense candidates|5 pilot judgments, caller-supplied query providers required|
|Statutory references|9 editions, 2,672 sections, 11,421 fragments, 25 acquisitions deferred|
|Citation identity|1,371 keys for 721 expansion documents|
|Professional validation|Pending, no authoritative or treatment claims|

The version 3 scheduler and service reuse the original B1-P1-local-5617a9f6 algorithm 3ff126d1876d20d04b027521e51c501374c6797bf286ea80362664066b554b6b. CPU float32, 1024/384 dimensions and BGE-M3 snapshot 5617a9f61b028005a4858fdac845db406aefb181 remain unchanged. Historical B0 equivalence is partial because historical row revisions and MiniLM weights remain unconfirmed.

Read-only SQLite integrity and foreign keys passed. All five PDF bodies, source mappings, stored norms, identifiers, timestamps and original trial hashes matched. Production database including SQLite indexes, Phase I backup database, B0 checksum manifest, baseline snapshot and configuration, scoped application/module metadata, model files and package pins matched. A2.8, A2.9 and A2.10 audits passed. Protected evaluation preservation rests on authorized manifests and exclusion. No held-out content, entire backup tree or independent external index audit. No production writes or new document inference.

## Release SHA-256

Machine handoff evaluation/reports/a2/A2_11_FINAL_HANDOFF.json with digest 475f8da881bb5c15260bedd710965cc74f63f8a29e6bfd763693c8a8c6b48203. The companion .sha256 records this value. Full pinned reference inventory follows.

~~~
330ee1eba28e8b921ffd17290ed0eaf897679fd3257428138c98b754f72c3083  evaluation/corpus/b1_batch.py
4a4e3b1c26d97eb1d7f65669840f7e2b01904032226f6e19866c7c6f206a1eae  evaluation/corpus/b1_research.py
46eaef28ec4eb94fb265ce69b500ed8c97116cfaa3a66271910ce04bb97fa3a0  evaluation/corpus/test_b1_integration.py
44a63f07ba351b70913e611126c29790fb557c8cb7febb9b16ade1d562e3eccc  evaluation/corpus/b1_v2.py
79d65728015498f01c80133e3b3666319c379115a5174ec99f6d6b8e510d0cb4  evaluation/corpus/b1.py
56d28f059be422e79f02a6576abb97857485c626c62f3ab160f202a518ed7b60  evaluation/corpus/b1_retrieval.py
2b85caa6b3c67468cd7768f95ae3ccb05fc327c2b5d63544277fb58f645cc48b  evaluation/reports/a2/A2_11_REMAINING_WORKLOAD_INVENTORY.csv
e5ebb811beaa071a869079ecdb2381d6dafab365beeeb0accae22c2387903f05  evaluation/reports/a2/A2_11_EXECUTION_V2.json
62261373e6b942f7bd174221c42b8cb4d4a7376cf547ec844226d8bf87775199  evaluation/corpus/data/retrieval/b1/manifests/handoff.json
f49f7a1c848d0ff7c9c1772da41ab49d83811ce60e53afbc79b73c6862b5089c  evaluation/corpus/data/retrieval/b1/configuration/baseline.json
f46c638da92e002690986efc9c8270b174f818bc3af62f575b87b1f87929503a  evaluation/reports/a2/A2_11_B1_ELIGIBILITY_INVENTORY.csv
69fe507b5ac8f2d93ada7a7323efe130681f4a2b52b03a8a485f61ea7fd5f13a  evaluation/corpus/data/retrieval/b1/database/b1.sqlite
7436ff453f60f98f3d209067a60502bf6d087af422ef0373d14c9dfd0050badf  evaluation/corpus/data/retrieval/b1/logs/events.jsonl
a184f8d6712ddc2ed7d2d73d6e68ed8f90110eb2002d3dc69ffedc31d9d6cff3  evaluation/corpus/data/statutes/pass_02/registry.json
c68e87030f90e4c0cbbbec081b5e47b30cb0f50fc98c7caffada6ae9835c2494  evaluation/corpus/data/statutes/pass_02/handoff.json
9cb1dd0718671f9ab94ed3192849093651c7f3791903b4aad2bde25edb189500  evaluation/corpus/data/expansion/pass_02/final/handoff.json
7b31c9a07e250c8493a3f493cfb80807b5a3ebeaa4d0ecfe425d0367097d3ac2  evaluation/corpus/data/expansion/pass_02/final/citations.json
cc04f4c05b7e9a77db3b6f6ce6efe664e5095bcd75fda018aeece32d65231e7a  evaluation/corpus/data/expansion/pass_02/final/citation_links.csv
4d64cd0fc3956e2640ef9c9a5dec78f1822aa045d6843f9d0e04a894109215b4  evaluation/corpus/data/scalability/a2_10/handoff.json
65dc29e86fe7044c92f28e90cc94d35114f69e6aedf7d71571acaa8c57001e40  evaluation/corpus/data/statutes/pass_01/provisions/bns.json
6c1ef67c20777dcad805951ac3ef8d1ff7afa6391e3942e0a66cc6fdc020aa3b  evaluation/corpus/data/statutes/pass_01/provisions/bnss.json
f7ef19868fbe478af670f03bf762fbfd8e9a1e4f28d2fa010105bac9a19392cf  evaluation/corpus/data/statutes/pass_01/provisions/bsa.json
4e4b5b39082f76cacfff1f88bb517bea778d41fdb216871bdf045b095ec8e072  evaluation/corpus/data/statutes/pass_01/provisions/contract.json
8c06f63c83ce178a7a5739b9b5f78e8a29031e8aa5a7a9f659ce55bf91b56b5e  evaluation/corpus/data/statutes/pass_01/provisions/cpc.json
e8ffe6623d9eaa4773dbdd189063892f8e13719ef4fa934778ff8bc1da5116c2  evaluation/corpus/data/statutes/pass_01/provisions/crpc.json
e791a1755af67005860a85fbac9d7744fa83ef89cef5b3de882e401b2de5de43  evaluation/corpus/data/statutes/pass_01/provisions/iea.json
add9f2c0a5b2825ef423ae2c7a404a94ea55a17dff52d9a849adc92c42b1fef5  evaluation/corpus/data/statutes/pass_01/provisions/ipc.json
a93a4e38a0aea10022f7cd5dd6cb0e7af86c414ac7afb25001e59abf43533d87  evaluation/corpus/data/statutes/pass_01/provisions/it.json
~~~
