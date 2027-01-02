# A2.3 document and manifest contracts

[Document schema](../../corpus/judgment.schema.json) and [manifest schema](../../corpus/manifests.schema.json) use JSON Schema Draft 2020-12, version 1. All files are UTF-8. Use UTC ISO timestamps, calendar dates and lowercase hexadecimal SHA256. Preserve source strings and nulls in original_metadata. Normalized case fields, case numbers, party names, statutes and citations must have evidence. In particular, case_id and nc_display need semantic checks before assignment to case number or neutral citation. English representation does not prove original language. Null means unavailable. An empty list denotes no recorded entries. Distinguish pending legal review from technical quality and indexing.

## Identity

S01 source_id is year=YYYY/stem. document_id is sc- plus full SHA256 of UTF-8 S01/ followed by that key. It excludes title, extracted text, language and processing version. A publisher change of path is an alias to reconcile. canonical_id links representations after identity review. Count distinct confirmed canonical IDs only. Keep translations as representations under the same canonical decision. Preserve separate decisions on the same docket. duplicate_of links the discarded alias.

common.paragraph_id produces document ID, p, normalized paragraph content SHA256 and occurrence separated by colons. Whitespace changes preserve identity. Number equal paragraphs from one in document order within a representation. Preserve page, representation, processing version and previous ID crosswalk when segmentation or wording changes. This helper is ready, paragraph extraction remains future work.

## Manifests under data/manifests

|File or future path|Key, integrity and purpose|
|---|---|
|sources.json|Year, public partition URL, local checksum, observation timestamp and row count. LOCAL records observation, not proof of origin.|
|candidates.json|Snapshot linked by manifest_sha256 and policy_sha256. Each ranked ID retains the source checksum, URL, original projected fields, normalized values, provisional evidence and reasons. Skips use zero-based run offsets. Duplicates are diagnostic entries.|
|acquisitions.json|Keyed by document ID. Cumulative charged bytes, attempts, reservation, timestamp, source URL and checksum, final PDF hash and failure reason. logs/acquisition/events.jsonl under data is an append-only diagnostic stream, never the counting authority.|
|processed/ID.json|Planned processed envelope. details should reference the versioned judgment record, original text and cleaned text, extraction method and hashes.|
|validation/ID.json|Planned validation envelope. details should contain reviewer, technical results, canonical identity, issue evidence, completeness and independent legal-review status.|
|quarantine/ID.json|Planned quarantine envelope. details should contain reviewer, restricted artifact reference, reason and release conditions.|

The final three envelopes use source_sha256 for the source snapshot, artifact_sha256 for the object under assessment and updated_at for the event. Set unknown hashes to null. Keep history per processing version. Upsert the latest record by stable ID. The schemas describe contracts. The CLIs perform targeted integrity checks without requiring a JSON Schema package.

Acquisition snapshots are replaced atomically per file under the pilot lock. A mismatching source/candidate pair fails closed. Regenerate from unchanged local sources if selection was interrupted. Keep source snapshots immutable after acquisition starts. Preserve configuration and manifests before any reselection. Never remove a ledger to reset a budget. A manifest hash detects drift but cannot authenticate malicious local edits.
