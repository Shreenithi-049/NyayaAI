# A2.3 independent corpus architecture

Local preparation only. [A2.1](A2_1_EXISTING_CORPUS_AUDIT.md) counted 99 distinct populated judicial texts, 50 statutory keys and 1,390 chunks. Unique validated judgments remain unknown. [A2.2](A2_2_ACQUISITION_FEASIBILITY.md) established the S01 metadata layout and a single successful PDF HEAD. No external verification repeated.

## Locations relative to evaluation/corpus

    common.py                  policy, IDs, shared utilities
    select_candidates.py       local Parquet to candidate manifest
    acquire.py                 controlled acquisition and recovery
    policy.json                default pilot policy
    judgment.schema.json       document contract
    manifests.schema.json      six manifest contracts
    test_pilot.py              offline synthetic tests
    .gitignore                 generated data and interpreter cache only
    data/
      metadata/parquet/year=YYYY/metadata.parquet
      raw/                     immutable acquired PDFs
      processed/               future text and versioned records
      manifests/               pilot state and future outcomes
      quarantine/              restricted future review artifacts
      statutes/                future dated statutory sources
      logs/acquisition/        event stream
      logs/processing/         future processing logs

Only empty runtime directories are prepared. The year path illustrates an input to supply later. Git omits empty directories. On a fresh checkout create the year path for authorized local inputs. Selection execution creates the other folders. Data stays outside evaluation/datasets and backend_fastapi. Keep this local tree private and trusted, without junctions or symlinks to unrelated volumes. Never place benchmark material or source code under data.

## Reuse and boundaries

[Ingestion map](A2_1_INGESTION_COMPONENTS.md) and backend_fastapi/app/services informed the following choices.

* Import open_courts.root for the public endpoint and acquisition.exclusive for a process lock. Its small SQLite lock file is created only by writing runs. No production connection. Production fetch buffers a full object, lacks shared pilot budgets and retries independently. The pilot uses bounded standard-library HTTPS instead.
* Follow open_courts.candidate for stem mapping and dates. Support absent titles and dates without falling back to a case number as a citation. Existing records() fetches remote partitions, so the pilot reads local PyArrow batches. Use separate provisional commercial terms because the application classifier does not verify these eight subject assignments.
* Future reuse candidates include open_courts.read_pdf and multilingual_pdf_processor.clean_digital_text for extraction, legal_document_processor.clean_judgment_text, extract_case_metadata and extract_legal_entities for cleaning, metadata and citation patterns, and case_processing_service for derived analysis. Route short texts rejected by the existing reader to review. No extraction here.
* Future identity review can use document_repository.content_hash, scripts/import_open_courts.py citation_key and duplicate logic. Its stage and publish paths and acquisition_repository affect database or embedding state. They remain outside this stage. Preserve multilingual_indexing_service._chunk_text and index_document for approved B1 work only.

No raw source is considered approved by virtue of a successful transport result. See [validation](A2_3_VALIDATION_RULES.md) and [B1 boundaries](A2_3_B1_INTEGRATION_PLAN.md).
