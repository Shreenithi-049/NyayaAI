# A2.2 source verification ? 31 December 2026

**Proceed first with Supreme Court metadata planning.** One public individual object was mapped successfully by HEAD. Hold High Court acquisition pending exclusion handling and a permitted, storage-safe route. This is a feasibility conclusion only.

Ten entries represent eight underlying sources after pairing S01/S02 and S03/S04. These are not eight disjoint document pools. Court decisions can recur across providers, portals and benchmarks. [A2.1](A2_1_EXISTING_CORPUS_AUDIT.md) found 131 judicial candidates and 99 distinct populated strings. Validated unique judgments remain unknown. No counts were added to that baseline.

|Entries|Current direct evidence|Decision|
|---|---|---|
|S01 / S02|Registry, maintainer README, year metadata and one mapped PDF HEAD 200|Primary source with attribution and document-level checks|
|S03 / S04|Registry, README, partition, TAR and exclusion metadata headers accessible. Unsigned PDF 403.|Use public metadata for future planning. Defer bodies.|
|S05|ACL paper and GitHub 200, A1 local gated data|Primary offline retrieval benchmark after gate confirmation|
|S06|Zenodo timed out. FIRE overview 200. Earlier record 200 and ZIP HEAD timeout.|Optional comparison. No new proof of file delivery.|
|S07 / S08|Task site and NER repository 200. Local datasets documented.|Evaluate isolated tasks subject to access agreements|
|S09 / S10|Direct timeouts. Earlier canonical India Code HTML and eCourts challenge observed.|Manual verification only|

## Evidence and constraints

[Registry](A2_2_SOURCE_REGISTRY.csv) records published or local sizes with scope. [Matrix](A2_2_LICENCE_AND_USAGE_MATRIX.csv) separates research from application use. Approval describes the licence grant for covered material only. S01?S04 and S06 have CC BY 4.0 evidence. S08 has an MIT dataset card subject to gate and rights review. S05/S07 remain noncommercial research only. S09/S10 have no established integration licence. Public access cannot clear personal data, third-party material, reporting restrictions or withdrawn decisions.

[Direct HTTP log](A2_2_ACCESS_TEST_LOG.csv) includes the initial sandbox curl 7 failure and subsequent authorized public checks. Anonymous requests had seven-second socket timeouts, Content-Length checks where present, and bounded reads of 45,000 bytes for lists, 600,000 for web pages, 4,500,000 for individual metadata partitions and up to 2,900,000 per research paper. Direct response bodies recorded total 3,587,815 bytes (3.42 MiB) against 20 MiB. HEAD lengths describe remote objects. Zero bytes on failures means no payload retained. This is application-level accounting, excluding network overhead and separately indexed search snippets. No judgment PDF bodies, archives, full datasets, OCR, inference, paid services or cloud provisioning. Paper text was examined in memory.

Reused [earlier portal and DOI checks](../A2_SOURCE_ACCESSIBILITY_AUDIT.md), [A1 authoritative records](../A1_5/AUTHORITATIVE_SOURCE_MANIFEST.csv), [A1 terms](../A1_3_DATASET_LICENCE_AND_ACCESS_REPORT.md) and [A2.1 storage](A2_1_STORAGE_FEASIBILITY.md). Indexed India Code references in the [statute inventory](A2_2_STATUTORY_SOURCE_INVENTORY.csv) establish discovery only. Legacy links can redirect. Amendment examples are partial observations. No consolidated edition certified.

## Manual resolution

1. Confirm account-level Hugging Face agreements before reusing the three local releases. Do not download duplicates. If AILA becomes necessary, open the Zenodo record, confirm DOI, licence, filename and availability without starting a transfer.
2. Open India Code interactively, search by title and Act number, verify Ministry and identifier, check effective amendments against [eGazette](https://egazette.gov.in/) and record version date, section commencement, territorial variations and reuse policy. Use A1 district court copies only as credited references.
3. For eCourts use the official form manually, complete its challenge, verify a known case and issuing court, then check publication and reuse conditions. No automated CAPTCHA attempts. No AWS credentials required for the recommended pilot.

See [acquisition tests](A2_2_ACQUISITION_FEASIBILITY.md), [benchmark isolation](A2_2_BENCHMARK_DATASET_PLAN.md) and [strategy](A2_2_RECOMMENDED_SOURCE_STRATEGY.md). No acquisition or implementation authorized by this report.
