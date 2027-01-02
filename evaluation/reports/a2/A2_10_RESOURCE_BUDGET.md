# Capacity decision and assumptions

Retain 1,000 provisional judgments. Permit planning only for isolated retrieval. All figures below are planning estimates in GiB, except counts. Current free 9.788, reserve 8.000. Negative free indicates an infeasible counterfactual.

|Target|Chunks|Low peak added|Expected peak added|High peak added|Expected free|Extra needed expected|Extra needed high|
|---|---:|---:|---:|---:|---:|---:|---:|
|1,000|9,790|0.726|0.966|1.482|8.822|0.000|0.000|
|2,000|19,580|1.712|2.168|3.189|7.620|0.380|1.401|
|5,000|48,950|4.671|5.777|8.309|4.011|3.989|6.521|
|10,000|97,900|9.603|11.790|16.842|-2.002|10.002|15.054|
|25,000|244,750|24.398|29.831|42.442|-20.043|28.043|40.654|

### Measured sample

Seed 20270102. Sort the 860 expansion rows by page count then ID and select one random record per equal-count stratum. 25 provisional primary labels and 5 source years. No pilot text. Join stored page strings by newline to approximate open_courts PDF input. Execute extracted Phase I clean_judgment_text, number_paragraphs, _best_text and _chunk_text function bodies without constructing services. The saved A2.5 pages can differ from fresh Phase I PDF extraction. Use the cached tokenizer.json with special tokens, no padding or truncation. Tokenization is measured on English texts only.

100 judgments produced 979 chunks, mean 9.79, median 7.0, range 1–65, nearest-rank P90/P95 18/29. 1,350,548 tokens including repeated context, 1379.5 per chunk, maximum 1,922. Overlap adds 436,314 characters to 5,103,851 (8.55%). Approximately 8,419 chunks extrapolated to the 860. No embeddings generated.

### Measured storage

779,099,778 logical bytes (743.01 MiB) across scoped research artifacts including external statutory originals. Sum only additive=1 in the profile. The other rows are embedded subsets, batch summaries or separate evaluation assets. Sizes in bytes, percentiles nearest-rank. Pilot sizes use authorized inventory file metadata only. Protected evaluation subtrees excluded. Working development artifacts and corrected release files are distinct stored copies, not extra judgments. Archives, applications, caches, reports and B0 are outside the corpus total. Largest combined core payload 9.05 MiB for sc-11df2dcbd6f26f71ca2ecc8fa48fe142f3f86fee6133c5203dc8a59a10bcc0b4. Batches 01–05 mean PDF + processing + enrichment MiB per document 0.589, 0.710, 0.604, 0.712, 0.658. Observed Pass 2 logical increment 523.78 MiB / 760 = 0.689 MiB per admission including support files. Prior 48 MiB buffer was a guard. No continuously observed temporary peak.

### Projection method

CSV storage fields are bytes. Each scenario treats all N research judgments as new B1 rows beside the unchanged 190 legacy rows to bound capacity. Existing research files already occupy disk. Only growth beyond 1,000 adds research artifacts. Charge observed marginal bytes plus incremental derived links, floored at the sum of projected PDF, processed and enriched growth. Relationship subset is informational only. No separate PDF copies or graph, duplicate database snapshot, downloads or cache rebuild included.

Low/expected/high scale average lengths and marginal bytes by 0.85/1/1.35 as sensitivity cases, not statistical confidence intervals. Ceiling of mean chunks times length factor times count. JSON uses 22734.74 bytes per BGE vector plus measured first-vector and MiniLM duplicates per document. Raw 4,096-byte float32 and hypothetical 2,048-byte float16 are alternatives only. Keep baseline JSON and precision. Sampled UTF-8 chunk text and paragraph JSON plus cleaned text, 16 KiB extra document fields and 256 bytes per chunk. Allow 15/25/40% SQLite padding and 3/5/8% current index overhead on payload. No dbstat measurement. Optional flat vector copy excludes ANN structure costs.

Add the existing SQLite clone once and 256/384/640 MiB temporary disk for WAL, stage and validation. These are planning allowances conditional on bounded transactions. A full second backup or export requires additional capacity. Processing plus enrichment extrapolate prior 384.48 + 293.67 seconds per 760. No comparable historical embedding throughput found. Measure seconds per chunk and MiniLM document in a later authorized trial before scheduling. Raw CPU and RAM do not establish sustained feasibility.
