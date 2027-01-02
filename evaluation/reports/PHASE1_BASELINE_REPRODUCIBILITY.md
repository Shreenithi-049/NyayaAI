# Reproducing B0

Revision `e48ed7dee65457c71f305ff5688ed5d3f4c9b41c` was run through existing backend services on Windows. Use the original private workspace layout and [configuration](../metrics/PHASE1_BASELINE_CONFIGURATION.json) to recover ignored files and check versions. The revision alone omits local weights, approved data and the snapshot. Retain the B0 runner, raw data, hashes and package together in access-controlled storage.

## Commands

The unified entry point is `backend_fastapi/venv/Scripts/python.exe -B evaluation/scripts/b0.py all`. It runs the following stages in separate processes. The final scorer checks fixed identifiers before publishing metrics. It expects all planned attempts, including surfaced errors.

From the repository root in PowerShell, with the existing environment, accepted research terms, cached checkpoints and enough free space for Windows paging above the 4 GiB reserve, run these commands sequentially. Check each exit code before continuing. Use a fresh isolated working copy for independent replication. The verifier compares against the sibling backup and refuses a changed revision.

```powershell
$python = "backend_fastapi/venv/Scripts/python.exe"
& $python -B evaluation/scripts/b0_verify.py
& $python -B evaluation/scripts/b0.py smoke
& $python -B -u evaluation/scripts/b0.py
& $python -B -u evaluation/scripts/b0.py datasets
& $python -B evaluation/scripts/b0_verify.py
& $python -B evaluation/scripts/b0_metrics.py
```

The service and dataset commands write separate JSONL streams. Existing IDs are skipped to permit translation and service resumption. Never mix changed settings, datasets or implementations in one stream. Check the NER batch and all ten summaries for completeness before reusing an interrupted run. Raw hash records and the detailed metric objects support rescoring with the last command. Human annotations should be versioned separately. Do not pass them into the inference process. Reconcile the narrative report after any rerun.

## Execution detail

* The first smoke query exercised isolated English retrieval. An early temporary directory guard error and a Windows worker pipe failure are infrastructure events. The partial three-language run directly in `raw_outputs/` and two additional retrieval pilot rows directly in `raw_outputs/B0/` are excluded. Only `raw_outputs/B0/services/` supplies service results. BL04, BL06 and LMT sit directly under `raw_outputs/B0/`. BL08 holds one timing row per call or NER batch.
* An immutable SQLite snapshot used memory-only temporary storage with write protection. Production and backup SHA256 matched. The snapshot has different physical bytes but matched the logical digest across all table rows in name order. SQLite carries the embeddings. No separate FAISS build was found. Application source files and stored model artifacts were compared read-only. Individual hash checks initially ran in memory and were consolidated in the verifier. The full cache inventory was completed during execution and checked again afterwards.
* Service entry points were hybrid search with ten requested results, citation finder and the civilian assistant with an empty history. HTTP, auth, search growth, upload processing, acquisition and history persistence were excluded. Socket operations were blocked and chat and Indian Kanoon keys cleared. BL09 used the 30 English queries in each mode. The third mode injected SourceUnavailable at the provider boundary and recorded calls. No live provider, purchase or quota was tested.
* Windows worker memory pressure caused a storage stop in the pilot. The scored services use the existing local IndicTrans2 implementation directly inside the evaluation process in place of its Windows worker transport. No application files changed. English retrieval ran first, then aligned Tamil and Hindi queries. One PyTorch thread was requested initially and four from the first non-English query. These are service timings under this configuration, not browser or production SLA estimates.
* Use the OpenNyAI pointers from D03 to select official test text and compare exact gold spans against module2_cpu._pass with the installed checkpoint. Only offsets and labels persist. D04 joins document sentences with spaces before summarisation and keeps the reference isolated. D05 selects each fixed IL-TUR source with its Hindi and Tamil target using row and ID. Character similarity uses Python SequenceMatcher with autojunk off. The first 11 directional calls ran with one thread before pausing for service execution. After an interrupted attempt the rest resumed with four threads and a 100-second deadline. Compare scores with that limitation. Raw text is withheld.
* BL08 uses perf_counter seconds, a nearest-rank P95, the first observation per experiment and subsequent means. First observations share process state and are not guaranteed cold. BL04 is a single batch. BL06 times the helper only. Supplementary times include comparison overhead. Explicit timeout rate counts surfaced timeout exceptions. Internal provider warnings are separate. Metric CSV uses n and denominator for ratios, or observation count and planned pool for means. Null indicates unavailable.
* Preserve all IDs, thresholds, category definitions and control modes for B1 and B2. B1 changes the corpus alone. B2 changes the algorithms on the same expanded corpus. Before comparison expand blinded relevance judgments across a pooled set, resolve duplicate identities, adjudicate disagreements, freeze applicability dates and rescore B0 against the common eligible set. Keep B0 operational results separately if a later provider-enabled run is approved.
