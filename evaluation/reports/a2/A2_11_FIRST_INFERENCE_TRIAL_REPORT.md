# A2.11 Pass 2(A) first inference trial

**TRIAL_PASSED_READY_FOR_PILOT**

One of one judgments completed with all three BGE chunks and one MiniLM document vector. No inference or model loading during verification. This establishes storage integrity only. Retrieval quality remains untested.

Pass 1 SHA-256 62261373e6b942f7bd174221c42b8cb4d4a7376cf547ec844226d8bf87775199 matched the independent pin and sidecar. Variant B1-P1-local-5617a9f6, BGE-M3 snapshot 5617a9f61b028005a4858fdac845db406aefb181. The supplied console output confirms 1 document, 10 chunk ceiling and zero existing embeddings. The sealed execution path requires B1-P1-local-5617a9f6-trial before start. Stage, fingerprint, batch 1, remaining capacity 9/8/7 and finish agree. The log omits literal argv and authorization. Separate user approval is external to the log.

## Measured timing

| Chunk | Tokens before truncation | BGE encode seconds |
|---|---:|---:|
| 0 | 1449 | 18.096269 |
| 1 | 1320 | 15.554770 |
| 2 | 1154 | 12.891191 |

Indices follow sequential batch-one commits. All below 8192. BGE loading including imports took 37.739459 s. BGE encode totaled 46.542229 s, averaging **15.514076 s/chunk** or **0.064458 chunks/s**. MiniLM loaded in 0.289954 s and its combined encode, validation and commit took 0.225747 s. Separate token counting and SQLite commit times were unrecorded. BGE encode excludes the explicit token count and commit.

Start to finish took 89.531032 s (29.8437 s/chunk or 0.03351 chunks/s including overhead). First monitor sample to finish spanned 99.582281 s. Exact shell duration including preflight and teardown is unknown.

## Measured resources

The console and start event agree on 10,450,399,232 available RAM bytes and 41,054,208 bytes process peak at that instant. Available RAM immediately before and after BGE load was 10,424,434,688 and 9,772,126,208 bytes. Minimum observed was 8,452,689,920 bytes (7.87 GiB). Process peak working set reached 2,022,776,832 bytes (1.88 GiB). This is the OS high-water counter, distinct from sampled working set.

Database grew from 49,152 to 237,568 bytes (+188,416 bytes). SQLite sidecars measured zero throughout. Short-lived journals and unrelated temp files are outside that observation. Disk free fell from 12,025,511,936 to 12,024,266,752 bytes (11.20 GiB), also the observed minimum. Volume changes include other activity. No observed threshold breach. The CSV includes all 41 events and two before-load readings without independent timestamps. Periodic samples are about three seconds apart.

## Planning estimates

At the observed BGE mean, 44 remaining pilot chunks take 11.38 minutes. Adding both loads once and four MiniLM intervals yields 12.03 minutes before other overhead. For 553 judgments and approximately 5,414 chunks, BGE alone takes 23.33 hours from scratch or 23.32 hours remaining. One load pair and 552 MiniLM intervals bring remaining time to 23.36 hours before preprocessing, verification, BGE commits, restarts and contention. Three chunks from one judgment cannot establish sustained throughput. Token lengths, memory pressure and CPU conditions can change substantially.

See A2_11_FIRST_TRIAL_EMBEDDING_INTEGRITY.md for evidence paths and hashes, A2_11_FIRST_TRIAL_RESOURCE_METRICS.csv for samples and A2_11_PILOT_EXECUTION_READINESS.md for the bounded next step.
