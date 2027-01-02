# SQLite inspection

Opened backend_fastapi/nyayaai.db with mode=ro and immutable=1 after checking zero WAL bytes. No application imports. Stored categories and distinct source files per category are [('ACT', 14, 14), ('JUDGMENT', 161, 161), ('LANDMARK_CASE', 15, 15)]. No dedicated statute, citation or FTS virtual table. Acts, sections, citations and paragraphs share the document row.

Integer id and UNIQUE(source_file, category) identify rows. Additional indexes cover id, external_id, case_name, file_hash and document_type. External ID lacks uniqueness. Combine numeric external_id and legacy /doc/ URL IDs in one IK namespace and use source_file for Dattam. Excluding mock 1 yields 183 keys. 183 rows have completed indexing. IDs 1,2,3,5,6,7,41 lack it. All 190 have vector rows. Status alone cannot establish visibility.

multilingual_index holds 1,390 BGE-M3 chunks at dimension 1024 across 190 documents. legal_entities and processing_jobs are empty. translation_cache holds 572 derived entries and document_intelligence six results. Jobs support retries and hashes. loaded_at, URLs, source tags and metadata support partial lineage. No enforced canonical case ID, rights ledger or mandatory validation history. Public cursor JSON tracks progress outside SQL.

## Live definitions

### legal_documents

    CREATE TABLE legal_documents (
    	id INTEGER NOT NULL, 
    	title VARCHAR NOT NULL, 
    	case_name VARCHAR, 
    	bench VARCHAR, 
    	judgment_date VARCHAR, 
    	acts TEXT, 
    	sections TEXT, 
    	paragraphs TEXT, 
    	short_title VARCHAR, 
    	source_file VARCHAR NOT NULL, 
    	category VARCHAR(13) NOT NULL, 
    	description TEXT, 
    	citation VARCHAR, 
    	year INTEGER, 
    	court VARCHAR, 
    	source VARCHAR, 
    	tags TEXT, 
    	file_type VARCHAR, 
    	file_path VARCHAR, 
    	extracted_text TEXT, 
    	summary TEXT, 
    	embedding TEXT, 
    	uploaded_by VARCHAR, 
    	external_id VARCHAR, 
    	document_url VARCHAR, 
    	pdf_path VARCHAR, 
    	case_type VARCHAR, 
    	judgment_text TEXT, 
    	acts_sections TEXT, 
    	judges VARCHAR, 
    	case_facts TEXT, 
    	legal_issues TEXT, 
    	arguments TEXT, 
    	court_reasoning TEXT, 
    	final_decision TEXT, 
    	loaded_at DATETIME NOT NULL, multilingual_embedding TEXT, extraction_method VARCHAR, detected_language VARCHAR, language_confidence FLOAT, extraction_status VARCHAR, extraction_metadata TEXT, file_hash VARCHAR(64), extraction_quality VARCHAR(32), ocr_status VARCHAR(32), ocr_confidence FLOAT, page_count INTEGER, ner_status VARCHAR(32), document_type VARCHAR(64), classification_confidence FLOAT, classification_method VARCHAR(32), classification_status VARCHAR(32), classification_indicators TEXT, indexing_status VARCHAR(32), metadata_json TEXT, processed_at DATETIME, 
    	PRIMARY KEY (id), 
    	CONSTRAINT uq_source_category UNIQUE (source_file, category)
    )

Declared foreign keys []

### multilingual_index

    CREATE TABLE multilingual_index (
    	id INTEGER NOT NULL, 
    	document_id INTEGER NOT NULL, 
    	embedding_vector TEXT NOT NULL, 
    	model_name VARCHAR(128) DEFAULT 'BAAI/bge-m3' NOT NULL, 
    	embedding_dim INTEGER DEFAULT '1024' NOT NULL, 
    	document_language VARCHAR(16) DEFAULT 'en' NOT NULL, 
    	chunk_index INTEGER DEFAULT '0' NOT NULL, 
    	chunk_text TEXT, 
    	content_hash VARCHAR(64), 
    	indexed_at DATETIME NOT NULL, 
    	PRIMARY KEY (id), 
    	CONSTRAINT uq_ml_index_doc_chunk_model UNIQUE (document_id, chunk_index, model_name)
    )

Declared foreign keys []

### legal_entities

    CREATE TABLE legal_entities (
    	id INTEGER NOT NULL, 
    	document_id INTEGER NOT NULL, 
    	entity_text TEXT NOT NULL, 
    	entity_type VARCHAR(64) NOT NULL, 
    	source_language VARCHAR(16) DEFAULT 'en' NOT NULL, 
    	page_number INTEGER, 
    	start_offset INTEGER, 
    	end_offset INTEGER, 
    	extraction_method VARCHAR(32) DEFAULT 'rule-based' NOT NULL, 
    	confidence_score FLOAT, 
    	verification_status VARCHAR(32) DEFAULT 'unverified' NOT NULL, 
    	is_uncertain BOOLEAN DEFAULT (0) NOT NULL, 
    	created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
    	updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
    	PRIMARY KEY (id), 
    	FOREIGN KEY(document_id) REFERENCES legal_documents (id) ON DELETE CASCADE
    )

Declared foreign keys [(0, 0, 'legal_documents', 'document_id', 'id', 'NO ACTION', 'CASCADE', 'NONE')]

### processing_jobs

    CREATE TABLE processing_jobs (
    	id INTEGER NOT NULL, 
    	job_type VARCHAR(21) NOT NULL, 
    	status VARCHAR(10) NOT NULL, 
    	document_id INTEGER, 
    	file_path VARCHAR, 
    	file_hash VARCHAR(64), 
    	attempts INTEGER, 
    	max_attempts INTEGER, 
    	current_stage VARCHAR, 
    	last_error TEXT, 
    	result_summary TEXT, 
    	processing_time_seconds FLOAT, 
    	detected_language VARCHAR, 
    	extraction_method VARCHAR, 
    	confidence_score FLOAT, 
    	created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL, 
    	started_at DATETIME, 
    	completed_at DATETIME, 
    	metadata JSON, 
    	PRIMARY KEY (id)
    )

Declared foreign keys []

### translation_cache

    CREATE TABLE translation_cache (
    	"key" VARCHAR(64) NOT NULL, 
    	user_id INTEGER NOT NULL, 
    	source_hash VARCHAR(64) NOT NULL, 
    	source_language VARCHAR(2) NOT NULL, 
    	target_language VARCHAR(2) NOT NULL, 
    	model_name VARCHAR(160) NOT NULL, 
    	model_version VARCHAR(64) NOT NULL, 
    	glossary_version VARCHAR(64) NOT NULL, 
    	translated_text TEXT NOT NULL, 
    	created_at DATETIME NOT NULL, 
    	PRIMARY KEY ("key")
    )

Declared foreign keys []

## Growth

Integer keys and one-to-many chunks can represent 1,000, 5,000 and 10,000 judgments without immediate migration. Disk headroom, writer contention and vector decoding are practical constraints. Measure memory, latency and write duration on staged batches.
