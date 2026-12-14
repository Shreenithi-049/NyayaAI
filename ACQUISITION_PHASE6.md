# Phase 6 BGE-M3 indexing

New and revised Indian Kanoon text goes through the shared transactional publisher. It writes the document and validated chunks together. A failed revision keeps the last good revision searchable and leaves the acquisition plan resumable. The worker does not send text to an embedding API.

The local model remains BAAI/bge-m3 with 1,024 dimensions. Overlapping chunks are processed in groups of up to four. Failed groups retry individually. The indexer compares hashes, language, model, dimensions and vector values before reusing each chunk. It also verifies the document vector against chunk zero. An invalid document copy can be restored from the stored chunk without inference.

Official semantic searches require completed status and an active index. Before returning a hit the service checks all expected chunks against the current document. The repository list and direct document links remain available for inspection.

## Offline maintenance

From backend_fastapi with the project virtual environment active and the model cached locally, use the following commands.

```
python scripts/backfill_multilingual_embeddings.py --audit
python scripts/backfill_multilingual_embeddings.py --retry --batch 20
```

The audit reads canonical official records and reports counts. The default run and --retry repair incomplete or stale entries and reconcile status. The --batch option controls the number of document IDs loaded at a time. Each document commits independently. Use --force only for an intentional rebuild. Interrupted work can resume by rerunning --retry. Schedule bulk maintenance during low write traffic because SQLite serializes writers while each document is indexed.

## Verification

The initial audit found 149 valid indexes with unset status and two missing document vectors among 151 canonical records. The offline backend suite passed 72 tests including failure rollback, chunk repair, private upload exclusion, revision retrieval and job recovery. No paid provider calls were made.

The local backfill reconciled 149 statuses and indexed two documents. A separate read-only audit verified all 151 canonical records ready, with 1,349 chunks passing the official search filter. No records required another index pass. This measures local coverage only.
