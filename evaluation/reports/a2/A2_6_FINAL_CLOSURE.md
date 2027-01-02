# A2.6 • Technical closure

**Complete for offline enrichment.** 140 enriched, zero failures, 140 awaiting legal review, zero legally accepted and zero production eligible. A2.7 awaits approval. Historical commercial outcomes remain 107 provisional, 17 uncertain and 16 rejected. All remain included. Three technical warnings and one page requiring OCR review carry forward.

## Reuse and integrity

The [pipeline](../../corpus/enrich.py) reuses common hashing, atomic placement, locking and space guards, A2.5 page text and lines, A2.4 identities and source metadata. [Rules](../../corpus/legal_rules.py), [classification](../../corpus/domains.py) and [deduplication](../../corpus/dedup.py) operate independently of production. The existing citation key convention was adapted for Unicode. No new dependencies, OCR, downloads, PDF extraction, inference, benchmark labels, B1 or indexing.

Input [A2.5](../../corpus/data/processed/a2_5/handoff.json) SHA256 bfffcdf7a326a89fb78cd7dacfcfecbe6614622f06997461efa4b564a539f144 matched. Verified 140 PDF and processed pairs, pilot manifest, 11 supporting inputs and six configuration files. Targeted before/after hashes matched for the live and Phase I databases and B0 checksum manifest. Path, size and modification-time inventories matched for backend app and scripts, frontend src and public, and eight local model weights. These checks did not rehash entire backups.

## Results

- [Metadata](A2_6_METADATA_EXTRACTION_REPORT.md) populated 1,780/2,380 slots with 36 conflicts in 34 records.
- [Entities](A2_6_LEGAL_ENTITY_EXTRACTION_REPORT.md) mapped 41,083/41,083 mentions including [16,636 statutory](A2_6_STATUTORY_REFERENCE_REPORT.md) and [7,424 judicial](A2_6_JUDICIAL_CITATION_REPORT.md) references. [Relationships](A2_6_RELATIONSHIP_EXTRACTION_REPORT.md) total 24,540. [Identity review](A2_6_DEDUPLICATION_REPORT.md) found one same-docket pair.
- [Taxonomy](../../corpus/taxonomy.json) v2.6.1 has 33 labels across nine parents. [Coverage](A2_6_MULTI_DOMAIN_COVERAGE.csv) shows 139 named primary and 90 secondary assignments. Of 140 classifications, 119 are provisional and 21 uncertain including one unknown. Arbitration leads with 34, followed by civil procedure, contract and insolvency with 15 each.
- Phrase weighting prioritizes stated issues, then opening context and body support. Require multiple hits with context or breadth and score ≥9. Keep up to four within 60% or more of the leading score. Unknown, scores below 15 or margins ≤2 trigger uncertainty. Incidental references may still outrank central issues. The English pilot cannot establish multilingual performance or legal accuracy.
- Active processing totaled 68.197 s across current records. Generated runtime storage was 27,001,719 bytes (25.75 MiB). Free space was 9.49 GiB against an 8 GiB reserve. [Tests and review instructions](A2_6_TEST_REPORT.md) detail pilot corrections and timings.

## Reproduction from repository root

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
& $py -B -m unittest discover -s evaluation/corpus -p 'test_*.py'
& $py -B evaluation/corpus/enrich.py --dry-run
& $py -B evaluation/corpus/enrich.py --pilot --execute
& $py -B evaluation/corpus/enrich.py --execute
& $py -B evaluation/corpus/enrich.py --execute
~~~

Dry run is default. Preflight checks the full pinned manifest even for subsets. --manifest accepts an identical input copy. Repeat --id for exact handoff keys or use --pilot. --limit takes the first N selected including cached items. --output must be a dedicated a2_6-prefixed directory under evaluation/corpus/data/processed. Use a fresh directory for changed configuration. --execute resumes verified records under a lock. --refresh-pilot is restricted to trial replacement before expansion. The last command verifies reuse. Structured events.jsonl includes trial history. Count current records from the handoff.

## Handoff after approval

Use [local handoff](../../corpus/data/processed/a2_6/handoff.json) SHA256 787f4f986143b4417e7224fd9e003bb06b1c2b1b6ab219f54ec73232c530a2e6 with [schema](../../corpus/enrichment.schema.json), referenced outputs, A2.5 page evidence, [metrics](A2_6_DOCUMENT_ENRICHMENT_METRICS.csv) and [blank review queue](A2_6_MANUAL_VALIDATION_QUEUE.csv). Runtime data is Git-ignored. Prioritize unresolved dates, judge lists, citation and statute links, minority domains, source warnings and independent missed-mention inventories. No review decisions have been made.
