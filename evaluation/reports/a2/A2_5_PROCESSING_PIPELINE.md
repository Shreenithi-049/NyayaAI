# A2.5 offline legal document processing

[Project scope](../../research/PHASE2_LEGAL_DOMAIN_SCOPE.md) • [A2.4 closure](A2_4_FINAL_CLOSURE.md) • [quality](A2_5_EXTRACTION_QUALITY_REPORT.md)

## Run from the repository root in PowerShell

    $py = '.\backend_fastapi\venv\Scripts\python.exe'
    & $py -B evaluation/corpus/process.py --dry-run
    & $py -B evaluation/corpus/process.py --pilot --execute
    & $py -B evaluation/corpus/process.py --batch-size 10 --execute
    & $py -B evaluation/corpus/process.py --limit 10 --dry-run
    $id = (Get-Content -Raw evaluation/corpus/data/manifests/pilot_handoff.json | ConvertFrom-Json).documents[0].document_id
    & $py -B evaluation/corpus/process.py --id $id --dry-run
    & $py -B evaluation/corpus/process.py --manifest evaluation/corpus/data/manifests/pilot_handoff.json --output evaluation/corpus/data/processed/a2_5 --dry-run

No flags means read-only verification. --manifest accepts the frozen snapshot or a byte-identical copy. A new collection needs a separately reviewed source adapter. --output must be a dedicated subfolder of evaluation/corpus/data/processed. --pilot takes the middle page-length record in each year/outcome group, then fills to ten with extremes and quartile positions, breaking ties by document ID. The pilot uses historical labels only to ensure representation. Full processing uses every identity. Repeat --id to select multiple documents. --limit truncates the selection before skipping cached records. --batch-size controls sequential groups. No CLI option filters legal subjects.

--execute verifies existing output hashes and processes missing records. Use --reprocess only for intentional regeneration. It replaces the selected A2.5 files and refreshes timestamps. For changed code, use a fresh output folder or explicitly select every previously processed record with --reprocess. Recheck the handoff and refresh report metrics after intentional changes. Structural text and IDs are deterministic for pinned inputs and software. Timings and execution timestamps vary.

## Components and controls

[process.py](../../corpus/process.py) verifies the [pilot handoff](../../corpus/data/manifests/pilot_handoff.json), eleven pinned inputs, 140 identities, file sizes, PDF hashes, acquisition status, S01 URLs, source hashes and historical labels. It reuses [common.py](../../corpus/common.py) for stable paragraph IDs, hashing, disk checks, process exclusion and atomic writes. The tiny SQLite lock is local to the output directory. No production connection. The CLI checks an 8 GiB floor, allocation allowance and a 32 MiB preflight per document. It writes one document and an atomic checkpoint at a time. events.jsonl is an operational history, not a counting source. A stale checkpoint or orphan output stops automatic reuse. Investigate and reprocess explicitly.

[structure.py](../../corpus/structure.py) uses PyMuPDF 1.24.3. The existing open_courts.read_pdf joins pages and rejects short inputs. The screening reader keeps evidence and hashes but discards original pages. A fresh digital extraction is needed for original text, lines, layout and margins. Reuse the A2.4 whitespace hash and recorded evidence as consistency checks. No commercial terms enter segmentation, cleanup or quality decisions. Source or evidence inconsistencies halt the run. Unreadable pages retain explicit failure records. Blank pages are distinguished from failed extraction, with graphical content flagged for OCR review. Partial means some pages extracted and others blank or failed. Failed means no extracted page. Repaired PDFs and sparse pages can require review even if technically processed.

## Schema and downstream contract

[Processed schema v2](../../corpus/processed.schema.json) is a sibling to the untouched [v1 judgment](../../corpus/judgment.schema.json) and [manifest](../../corpus/manifests.schema.json) contracts. Keep document_id, source_id, original_metadata and source_pdf_sha256. Instead of populating v1 primary_domain from an older benchmark, store historical_screening separately. legal_domains supports a pending status and extensible labels, subdomains, evidence and uncertainty. No general labels assigned. Preserve available_languages as publisher metadata. Original language remains unknown unless separately established. Technical status, legal review, relevance, acceptance and production eligibility are independent.

Each document JSON stores raw text once under pages and cleaned text once under paragraphs. References are local JSON pointers to those arrays. Page records carry physical numbers, embedded labels, observed reporter folios, diagnostics and raw SHA256. For exact joins and paragraph semantics see [traceability](A2_5_CLEANING_AND_TRACEABILITY_REPORT.md). The versioned handoff keys records by stable document ID. Resolve its output filenames relative to the handoff folder and PDF paths relative to the project root. Use the original manifest and its checksum map for historical verification. Do not treat outputs as approved for publication.

Future authorised source types can reuse the page and structure functions with different identity, licence and metadata adapters. Only this Supreme Court pilot and synthetic fixtures were exercised. No court-specific performance claim for other sources.
