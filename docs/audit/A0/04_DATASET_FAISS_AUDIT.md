# A0.5 | Local corpus and vector audit

2026-12-27. backend_fastapi/.env selects sqlite:///./nyayaai.db. With backend_fastapi/run_local.py launched from backend_fastapi this resolves to backend_fastapi/nyayaai.db (71,258,112 bytes). No shell URL override or sibling WAL observed. Live process working directory and overrides unknown. Excluded 12,288-byte backup, empty acquisition lock, cursor, uploads, archives and training assets. SQLite URI mode=ro, immutable=1, in-memory temp storage. Aggregate snapshot only.

## Tables

|Table|Count|
|---|---:|
|alembic_version|1|
|lawyer_analysis_results|18|
|users|3|
|legal_documents|190|
|analysis_results|5|
|judicial_analysis_results|0|
|pending_registrations|0|
|multilingual_index|1390|
|processing_jobs|0|
|legal_entities|0|
|translation_cache|572|
|document_intelligence|6|

## Identity and completeness

189 of 190 rows pass reconstructed source checks from backend_fastapi/app/repositories/document_repository.py valid_source (normalized numeric Indian Kanoon ID including legacy URLs, or validated Dattam source filename). One nonnumeric external ID fails. official_source chooses one per identity. Unique cases across providers unknown. Duplicate surplus counts rows beyond the first. Missing means null or blank, not placeholder validation. Raw body uses judgment_text then extracted_text. Index input follows services/multilingual_indexing_service.py _best_text with description, summary and title fallbacks and tag stripping. Short is a screening threshold. No verified domain labels. Commercial proxy counts English commercial dispute(s), court(s), suit(s) or arbitration, including incidental mentions. True coverage unknown.

|Check|Count|
|---|---:|
|No body (judgment_text or extracted_text)|47|
|Nonempty body under 500 stripped characters|7|
|Empty index input|0|
|Index input under 500 characters|54|
|Commercial phrase in title or index input|0|
|Neither URL field nor HTTP source|0|
|Docs with unexpected chunk count|0|
|Docs missing index rows|0|
|Docs with nonsequential chunk IDs|0|
|Invalid chunk vectors|0|
|Hash mismatch vs stored chunk|0|
|Docs with stale or different chunk texts|0|
|First vector differs from document vector|0|
|Missing title|0|
|Missing judgment_date|47|
|Missing year|0|
|Missing court|0|
|Missing citation|143|
|Missing document_url|37|
|Missing external_id|69|
|Missing detected_language|190|
|Missing embedding|0|
|Missing multilingual_embedding|0|
|Distinct source identity|183|
|Duplicate surplus source identity|6|
|Distinct external_id|121|
|Duplicate surplus external_id|0|
|Distinct raw nonblank body|142|
|Duplicate surplus raw nonblank body|1|
|Distinct index input|185|
|Duplicate surplus index input|5|
|Orphan chunk rows|0|

## Distribution across raw records

Category is a stored label. LANDMARK_CASE is separate. Court labels include noncourts. Year uses stored year. Index language is a script heuristic, counted once per document per label.

|category|Count|
|---|---:|
|ACT|14|
|JUDGMENT|161|
|LANDMARK_CASE|15|

|document_type|Count|
|---|---:|
|Unknown|158|
|judgment|32|

|file_type|Count|
|---|---:|
|API|36|
|JSON|10|
|PDF|144|

|court|Count|
|---|---:|
|Allahabad High Court|9|
|Andhra HC (Pre-Telangana)|1|
|Andhra Pradesh High Court - Amravati|3|
|Bombay High Court|3|
|Calcutta High Court|6|
|Constitution Article|9|
|Constitution and Amendments|1|
|Delhi District Court|1|
|Delhi High Court|5|
|Gauhati High Court|2|
|Gujarat High Court|2|
|High Court  for State of Telangana|1|
|High Court Of Chhattisgarh|1|
|High Court Of Rajasthan|1|
|High Court of Andhra Pradesh|1|
|High Court of Delhi|1|
|High Court of Gujarat|1|
|High Court of Himachal Pradesh|1|
|High Court of Jammu and Kashmir|1|
|High Court of Jharkhand|1|
|High Court of Karnataka|1|
|High Court of Kerala|1|
|High Court of Madhya Pradesh|1|
|High Court of Manipur|1|
|High Court of Meghalaya|1|
|High Court of Punjab and Haryana|1|
|High Court of Sikkim|1|
|High Court of Tripura|1|
|High Court of Uttarakhand|1|
|Jammu & Kashmir High Court|1|
|Jharkhand High Court|2|
|Karnataka High Court|1|
|Kerala High Court|7|
|Lok Sabha Debates|2|
|Madhya Pradesh High Court|1|
|Madras High Court|7|
|Manipur High Court|1|
|Orissa High Court|1|
|Patna High Court|3|
|Punjab-Haryana High Court|5|
|State Consumer Disputes Redressal Commission|3|
|Supreme Court - Daily Orders|4|
|Supreme Court of India|46|
|Union of India - Section|46|

|year|Count|
|---|---:|
|1860|16|
|1872|3|
|1950|14|
|1955|1|
|1961|1|
|1962|1|
|1966|1|
|1967|1|
|1972|1|
|1973|2|
|1974|4|
|1975|2|
|1978|2|
|1979|1|
|1982|2|
|1984|2|
|1985|1|
|1986|1|
|1990|1|
|1993|1|
|1994|1|
|1995|2|
|1996|2|
|2002|1|
|2003|2|
|2005|10|
|2006|2|
|2008|1|
|2009|1|
|2010|2|
|2011|1|
|2012|4|
|2013|2|
|2014|1|
|2015|3|
|2016|1|
|2018|1|
|2019|13|
|2020|4|
|2021|3|
|2022|8|
|2023|6|
|2024|34|
|2025|4|
|2026|23|

|indexing_status|Count|
|---|---:|
|Unknown|7|
|completed|183|

|Source|Count|
|---|---:|
|Indian Kanoon explicit|121|
|Indian Kanoon URL|37|
|Dattam high|28|
|Dattam supreme|4|

|Index language by document|Count|
|---|---:|
|en|180|
|hi|9|
|ta|1|

## Vector storage

multilingual_index stores JSON text, 1,390 mappings to 190 documents, all tagged BAAI/bge-m3, embedding_dim 1024. en 1,336 / hi 52 / ta 2 rows. _chunk_text uses 6,000 characters and 500 overlap. Checked ordered slices, SHA-256, nonzero finite arrays with absolute values <=1.001 and first vector equality. Dimensions alone cannot establish model provenance or semantic correctness. Document fields are separate from chunk counts.

|embedding decoded dimensions (0 invalid)|Count|
|---|---:|
|384|190|

|multilingual_embedding decoded dimensions (0 invalid)|Count|
|---|---:|
|1024|190|

|Chunks per document|Count|
|---|---:|
|1|115|
|2|19|
|3|8|
|4|4|
|5|4|
|6|1|
|7|4|
|8|2|
|10|2|
|11|1|
|13|1|
|14|1|
|16|1|
|17|3|
|18|1|
|19|3|
|22|1|
|23|3|
|25|2|
|26|1|
|31|1|
|32|1|
|33|1|
|35|1|
|36|1|
|38|1|
|40|1|
|56|1|
|59|1|
|68|1|
|73|1|
|95|1|
|164|1|

FAISS not found in inspected Python, notebooks, Markdown or main dependency list. No .faiss, .index or .idx file located in scoped tree. No FAISS path, type, vector total or ID map established. No serialized index opened. services/embedding_service.py build_index is a stub. services/multilingual_search_service.py uses NumPy against SQL rows.

## Ingestion

Under backend_fastapi/scripts/ inspect acquire_indian_kanoon.py, import_open_courts.py, daily_sync.py, generate_embeddings.py and backfill_multilingual_embeddings.py. Under backend_fastapi/app/services/ acquisition.py, acquisition_repository.py, open_courts.py, ik_ingestion_service.py and search_growth.py cover acquisition and publication. dataset_loader.py and app/dataset/{acts,judgments,landmark_cases} contain a seed path and six JSON examples, not additional verified records. Module2 training JSONL and model artifacts excluded. No ingestion, reindex, PDF existence check or external reconciliation performed.

## Reconstructed repository view

Replaying official_source preference (nonempty judgment, extracted body, external ID, embedding presence then row ID) leaves 183 completed representatives with first vectors, comprising 160 JUDGMENT, 15 LANDMARK_CASE and 8 ACT. Of those 40 lack a nonempty primary body (17, 15 and 8 respectively). The 7 null indexing statuses are outside this selection. Candidate eligibility is distinct from actual returned hits. The broader substring commercial in title or first nonempty body/description matches 28 raw records, illustrating sensitivity to the proxy. No subject classification inferred.
