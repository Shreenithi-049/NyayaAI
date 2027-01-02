# A2.5 closure • 31 December 2026

**Technical processing complete.** All 140 Supreme Court PDFs have one version 2.5.2 output. Zero partial or failed documents. 3,874 physical pages yielded text. Three documents remain flagged for technical inspection, including one page for possible OCR. No OCR was performed.

The historical pilot retains 107 commercial provisional, 17 uncertain and 16 commercial-screening-rejected records. All groups were processed identically. All 140 general classifications and substantive relevance determinations remain pending. All 140 legal reviews remain unreviewed. Zero accepted and zero eligible for production retrieval. Future scope is recorded in [Phase II legal domain scope](../../research/PHASE2_LEGAL_DOMAIN_SCOPE.md).

## Frozen inputs and A2.6 handoff

* [A2.4 source manifest](../../corpus/data/manifests/pilot_handoff.json) SHA256 af5089a162a6294f35daa5fe95a1e8f5f443cabdac0fca6b92a5cd078be62948. Its eleven supporting files, all PDF hashes, 140 unique document IDs and source metadata links passed verification before and after processing.
* [Versioned processing handoff](../../corpus/data/processed/a2_5/handoff.json) SHA256 bfffcdf7a326a89fb78cd7dacfcfecbe6614622f06997461efa4b564a539f144. The documents map identifies every raw PDF and derived record, path, checksum, status, metrics, review flags and original screening outcome. The configuration and supporting_sha256 sections pin code, schemas and supporting inputs.
* Reuse each sibling document JSON named by output, the [record contract](../../corpus/processed.schema.json), [original metadata](../../corpus/data/manifests/next/candidates.json), [source partitions](../../corpus/data/manifests/next/sources.json), [screening evidence](../../corpus/data/processed/screening.json), [technical queue](A2_5_TECHNICAL_REVIEW_QUEUE.csv) and [OCR queue](../../corpus/data/processed/a2_5/ocr_review.csv). The handoff is the identity allowlist. Preserve PDF and text hashes separately for future duplicate review. No metadata classification or new deduplication stage has been implemented.

## Verification and protection

[Pipeline and commands](A2_5_PROCESSING_PIPELINE.md) • [Tests and pilot](A2_5_TEST_REPORT.md) • [Quality](A2_5_EXTRACTION_QUALITY_REPORT.md) • [Document metrics](A2_5_DOCUMENT_PROCESSING_METRICS.csv) • [Cleaning and source mapping](A2_5_CLEANING_AND_TRACEABILITY_REPORT.md) • [Paragraph structure](A2_5_PARAGRAPH_STRUCTURE_REPORT.md)

51 tests passed. Pilot and full resume checks passed. 44,329 distinct mapped units including 11,723 header units. Every referenced line range reconstructed its cleaned unit. All 1,638 prior evidence passages matched their source pages. Technical traceability does not imply legally correct boundaries, completeness or accuracy.

New runtime data totals 39,492,787 logical bytes (37.66 MiB), including 39,275,369 bytes for document records plus handoff, OCR queue, events and lock. Code and reports excluded. Approximately 9.51 GiB free at verification, above the 8 GiB reserve. Original PDFs were neither copied nor modified. Runtime files are local and Git-ignored.

Targeted before/after checks matched the production SQLite and Phase I backup database SHA256, B0 checksum-manifest SHA256, both original schema hashes and path, size and modification-time inventories for 251 application and script files and eight model checkpoints. These checks do not constitute a fresh byte audit of every backup or model. All writes were confined to independent processing infrastructure, test fixtures, derived data and documentation. No application integration, B1 database, embeddings, indexing, model inference, training, data downloads or later phase work.
