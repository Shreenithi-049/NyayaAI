# Phase 4 — Provider identity and revision handling

14 December 2026. Offline validation only. The active repository was queried read-only. No paid acquisition was run and no official record was deleted or migrated.

## Reconciliation

Run `python -m scripts.audit_provider_ids` from backend_fastapi to inspect the configured SQLite database in read-only mode. This reports local aliases and matching full-text hashes without printing the underlying legal text.

The snapshot contains 158 rows previously treated as official. One record (local ID 1) has the nonnumeric test identifier test_mock_001. Excluding this fixture and six repeated IDs yields 151 distinct numeric Indian Kanoon IDs. This corrects the earlier estimate of 152. Numeric identity checks cannot independently verify provider provenance.

| Indian Kanoon ID | Full-text local ID | Retained legacy ID |
|---|---:|---:|
| 1218090 | 97 | 2 |
| 1127741 | 96 | 3 |
| 1373165 | 132 | 5 |
| 1130386 | 133 | 6 |
| 1771195 | 134 | 7 |
| 1199182 | 29 | 41 |

The repository uses a SQL window function to select one representative per normalized ID. Selection prioritizes body text, extracted text, explicit external ID, an available multilingual embedding and then the lowest local ID. Repository lists, counts and official retrieval use these representatives. Direct local lookups retain access to legacy rows. Existing references and category labels stay in place. This is logical reconciliation and does not reclaim disk space.

Provider IDs 176798616 and 190980696 have identical normalized text. They remain distinct sources pending review. A text match alone cannot establish that one source should replace the other.

## Writes and updates

The acquisition worker and interactive research paths use the same transactional publisher. New documents require a valid identifier and a full readable body. Existing legacy records lacking body text are eligible for enrichment in place. The SQLite writer takes a transaction write reservation before the final identity lookup. All cooperating application writers use the reservation or the same serialized creation helper. Raw SQL and third-party tools can bypass these checks. There is no new unique constraint that could invalidate old rows.

The publisher compares SHA-256 hashes of normalized Unicode and whitespace on demand. PDF file hashes and chunk hashes retain their existing meanings. An unchanged complete body skips inference. The publisher can update supplied title, court, date and citation fields without regenerating vectors, or repair missing multilingual chunks. Body changes preserve the local ID, update the processed text and English vector, and invoke the existing chunk-aware multilingual indexer. A failed index rolls back the entire revision. Outdated PDF references and extracted copies are detached from the revised record. Historical files are not physically deleted. The research PDF endpoint can regenerate a copy. Existing historical analyses are not rewritten.

## Revalidation controls

The ordinary acquisition plan skips existing full documents. A named refresh checks the IDs discovered by that separate plan, including known IDs. Preview, without network or database writes:

```powershell
python -m scripts.acquire_indian_kanoon --start 1990-01-01 --end 1990-12-31 --court supremecourt --refresh review-01
```

The same refresh name and scope resume the same checkpoints. A different name starts a separate plan with a separate spend allowance. As described in [Phase 3](ACQUISITION_PHASE3.md), live execution needs explicit execution and budget flags. A completed refresh does not rerun automatically. A named refresh can only see IDs returned by its search windows. Documents omitted by the provider require separate revalidation. The daily scheduler belongs to Phase 5.

## Limitations

The normalized comparison ignores whitespace-only differences. It does not establish which of two conflicting provider versions is newer without a trustworthy upstream revision marker. The latest successfully fetched content is used. The SQL representative selection and serialized write path should be benchmarked on larger collections. User uploads continue to use the separate private review path.


## Verification

All 65 backend tests and six multilingual pipeline checks passed offline. Tests included ten competing writes to one provider ID, alias preservation, a metadata-only change, formatting-only text, a rollback after failed indexing, a named refresh restart and real MiniLM/BGE-M3 retrieval after a synthetic revision. No production revision was fetched. SQLite runtime files may change during read-only inspection.
