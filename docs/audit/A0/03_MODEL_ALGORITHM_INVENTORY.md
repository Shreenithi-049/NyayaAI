# A0.4 | Execution inventory

Paths relative to backend_fastapi/app/services unless prefixed api/ under app. Feature IDs in 02. **A** Active implementation means a wired source path with direct algorithm evidence. **U** Implemented but runtime unverified covers conditional dependencies. **P** Partially integrated. **C** Configured but unavailable in observed settings. **N** Not found. No package environment scan, so no defensible Installed but unused determination. Documentation claim only requires an identified claim without code. No inferred version for unpinned weights, internal rules or remote services. Cache entries indicate prior use only.

## Retrieval and sources

|Status and mechanism|Invocation, input and output|Consumers, failure path and limit|
|---|---|---|
|U local all-MiniLM-L6-v2|embedding_service.py EmbeddingService.embed lazy SentenceTransformer.encode text to list, empty input returns []. 384 dimensions observed in legacy column. semantic_search_service.py retrieve compares query with stored vectors. judgment_comparison_service.py _generate_chunk_embeddings encodes sections.|C2, L1-L3, L5b, J1-J4 where search/select used. Optional MiniLM contribution can drop out during search. J1 needs working encoder. No exact revision established.|
|U local BAAI/bge-m3|multilingual_embedding_service.py embed and embed_batch read MULTILINGUAL_MODEL, truncate at 8,000 characters, normalized dense vectors, batch size 4. multilingual_indexing_service.py index_document hashes overlapping chunks, aborts partial plan on failure, mirrors first vector. is_indexed validates correspondence.|C1-C3, L1-L5b and judicial lookup, eCourts ranking. 1,024 dimensions recorded. No sparse or multi-vector BGE path established. Invalid vectors skipped or search fails.|
|A local dense retrieval|multilingual_search_service.py search streams SQL rows in groups of 128, NumPy cosine, query variants, strongest matches by document then rank. official_only applies searchable_source. semantic_search_service.py retrieve combines MiniLM scores, can retry identifier candidates subject to index checks.|Shared search and direct multilingual endpoint. No guarantee of recall. Full vector scan grows with chunk count.|
|A rules and hybrid reranking|query_intelligence.py understand, references, score, rank, merge_research and legal_topics.json use terms, expansions, statute and title evidence, semantic scores and deduplication. hybrid_search.py english_query, sufficient, retrieve combine local and conditional live rows, preserve origin and warnings.|C1-C3, L1-L4, J1-J3 selection and precedent discovery. Translation failure may leave original query. Insufficient input can request clarification. No dedicated learned cross-encoder, BM25 engine or FAISS found (N). embedding_service.py build_index is pass.|
|U Indian Kanoon HTTP|indian_kanoon_service.py search_judgments, fetch_document_metadata, fetch_document_text, fetch_document_pdf_bytes through provider transport. ik_transport.py allowance, reserve, request. Search to live snippets or document bytes. search_growth.py schedule gates background ingestion.|Research, assistant, reader and professional research. Source errors may leave only local hits. api/research.py add_to_repository checks IK_ALLOW_DOCUMENT_RETENTION and disk space. No availability or retention permission inferred.|
|U public court ingestion|open_courts.py partitions, records, read_pdf and backend_fastapi/scripts/import_open_courts.py consume public S3 metadata and PDFs. acquisition.py and acquisition_repository.py handle separate provider acquisition.|Offline input to shared corpus. Failed acquisition cannot be assumed to refresh rows. No automatic corpus refresh established by startup.|
|U eCourts and local ranking|ecourts_service.py ECourtsService.search_cases to advocate_discovery.py Discovery.search, issue filters, pagination, name aggregation, BGE batch scoring, timed profile and case caches. Non-English pivot can call translate_issue via chat provider.|C5. Clarify, provider errors or missing cached profile possible. Same name can cover distinct advocates. Provider records require independent identity checks.|

## Reading, language and generation

|Status and mechanism|Invocation, input and output|Consumers, failure path and limit|
|---|---|---|
|A PDF, U OCR|private_analysis.py analyze_upload validates PDF header, category and 50 MiB limit, opens fitz stream, attempts OCR below 30 stripped characters if enabled and available. multilingual_pdf_processor.py handles PyMuPDF, pytesseract, script and page processing. extraction_quality_validator.py assess_page and should_retry_ocr support fuller extraction.|C4, S2, S9. Bad or encrypted PDF can fail. Unreadable pages flagged. Tesseract executable, trained languages, layout and numeric fidelity unverified.|
|A rules, P persistence|multilingual_ner_service.py MultilingualNERService.extract_entities uses PatternSpec and fixed confidence including 0.55. multilingual_classification_service.py classify, extract_metadata use weighted pattern scores and entity candidates. background_processor.py run_document_pipeline supports persisted jobs.|S4 rules and separate processing APIs. Zero legal_entities and processing_jobs. multilingual_document_service.py upload_with_extraction delegates to private processing with null document and job IDs. No automatic persistence inferred.|
|U local legal BERT models|module2.py model_path, models, analyze to module2_cpu.py predict with torch and Transformers token and sequence classification. backend_fastapi/module2_local/opennyai-760ae7d1/{ner,roles}/config.json identifies BertForTokenClassification and BertForSequenceClassification. NYAYAAI_MODULE2_MODELS can override or select rules. Offsets to entity spans, judicial passage logits to roles.|S4, document branch of C1/L4. api/module2.py _review can retry rules after inference failure. Directory suffix alone does not verify training lineage, weights or accuracy. No training executed.|
|A extractive QA and summaries|module2.py passages, answer and module2_reading.py explanation, respond, short_answer select evidence. case_processing_service.py process_judgment extracts fields. decision_support_service.py analyze returns issue or None. pdf_processor.py generate_summary takes first five sentence segments (A, called by ik_ingestion_service.py on ingestion). background_processor.py _generate_summary also uses five segments capped at 500 characters.|S3/S4, L5, J3. Missing fields and reported arguments can distort extraction. No general abstractive summarizer established for these paths.|
|U local IndicTrans2|translation_service.py direction_for, checkpoint_identity, TranslationService.translate_batch, IndicProcessor and seq2seq generate. en-indic-dist-200M revision 2cfd0a20057756d756bf3e53528f492afc52f91a, indic-en-dist-200M d66a2122ad6d28184f3dc3797b652bd80ae3f65f, indic-indic-dist-320M ffb7582b6d43791f1fb26b2153fc065f2e9ea575. TRANSLATION_*_DIR overrides. legal_translation.py glossary and reference_terms, cached_translation_service.py translate_cached, module2_translation.py translate_document, windows_translation_worker.py translate_batch.|S6, S4 and query pivot. 556 en-indic and 16 indic-en cache rows, none demonstrating direct Indic to Indic. Timeouts, busy and unavailable errors possible. Verify selected prose, negation and preserved citations.|
|U local IndicXlit|transliteration_service.py transliterate lazy XlitEngine beam 4 rescore false, romanized words to script, strips joiners.|S5. Service errors retain original with success false. api/transliteration.py raises 422. Transliteration preserves sounds, no meaning translation.|
|C Gemini, P OpenAI adapter|chat_model_service.py generate_chat_output selects Gemini generateContent or OpenAI Responses HTTP. Configured Gemini model string gemini-3.5-flash-lite. No corresponding key in inspected environment or backend .env. OpenAI branch unselected, no key observed. No endpoint/model validity check.|C1, L4, C5 issue translation. citizen_chat_service.py answer_turn sends role, conversation and planning catalog then uses retrieval and structured answer checks including source IDs and quotes. _offline permits ASCII English guide topics via assistant_guide.py lookup. Other failures can propagate or preserve available paragraphs. Source membership does not prove reasoning.|
|A template draft|legal_draft_service.py generate and pdf use supplied fields, optional research and ReportLab. Missing fields become bracketed prompts.|C6. Research exception returns empty list. No evidence of LLM drafting.|
|U SMTP|email_service.py send_verification_email delivers auth_service.py OTP through configured SMTP.|Registration and resend. Delivery failure can block verification. No credentials or connectivity checked externally.|

## Professional outputs

- **A** L1-L3, legal_research_service.py research checks local body, court, year, title, ID and a digit-bearing citation of at least five characters appearing within the first 1,800 characters. judicial_evidence.py passage uses numbered passage, HOLD pattern, reporting exclusions, exact normalized assertion or explicit negation for supporting or limiting, otherwise related. citation_service.py find can decompose claims for leads. argument_research_service.py analyze can run opposing research. Missing evidence limits labels. **N** independent citator, overruling or subsequent treatment verification.
- **A** L5, case_brief_service.py generate resolves namespace and extracts fields. compare requires facts and issue, returns semantic candidates and explanations. Invalid IDs and absent source sections restrict the report.
- **A** J1, judgment_comparison_service.py chunk_text, compare_judgments and calculate_legal_similarity combine section vectors and overlap. _estimate_similarity is word-set Jaccard, returns zero on empty text. J2 precedent_analysis_service.py extract_ratio truncates reasoning, decision or summary to 900 characters, citation_graph looks for citation strings. Missing references can yield no edges.
- **A** J3 legal_reasoning_service.py identify_ratio_decidendi falls back to final sentences, identify_obiter uses cues, confidence 0.82 or 0.55. J4 case_law_synthesis_service.py extract_principles, detect_conflicts and generate_legal_summary use repeated text, contrast terms and fixed prose including no-results branches. Confidence aggregates relevance. No calibrated correctness estimate demonstrated.


## Dependency evidence

Exact declarations from backend_fastapi/requirements.txt and requirements-translation.txt, then frontend/package.json dependencies. Ranges are declarations only. No install state inferred.

- requirements-translation.txt indictranstoolkit==1.1.1, sentencepiece==0.2.3
- requirements.txt fastapi==0.111.0, uvicorn[standard]==0.29.0, sqlalchemy==2.0.30, alembic==1.13.1, psycopg2-binary==2.9.9, pydantic==2.7.1, pydantic-settings==2.2.1, python-jose[cryptography]==3.3.0, passlib[bcrypt]==1.7.4, bcrypt==4.0.1, python-multipart==0.0.9, PyPDF2==3.0.1, pdfplumber==0.11.0, pymupdf==1.24.3, loguru==0.7.2, python-dotenv==1.0.1, httpx==0.27.0, sentence-transformers==2.7.0, numpy==1.26.4, reportlab>=4.0.0, ai4bharat-transliteration==1.1.3, pytesseract==0.3.10, Pillow==10.3.0, pdf2image==1.17.0, beautifulsoup4==4.12.3, lxml==5.2.2, langdetect==1.0.9, pyarrow==25.0.1
- Frontend @testing-library/dom ^10.4.1, @testing-library/jest-dom ^6.9.1, @testing-library/react ^16.3.2, @testing-library/user-event ^13.5.0, axios ^1.7.9, i18next ^27.2.11, i18next-browser-languagedetector ^8.3.1, lucide-react ^1.29.0, react ^18.3.1, react-dom ^18.3.1, react-i18next ^18.0.3, react-router-dom ^7.1.1, react-scripts 5.0.1, web-vitals ^2.1.4

Static nonstandard Python imports with example call sites relative to backend_fastapi. Includes optional imports and scripts. Script imports do not demonstrate serving use.

|Import|Example locations|
|---|---|
|IndicTransToolkit|app/services/translation_service.py|
|PIL|app/services/multilingual_pdf_processor.py|
|ai4bharat|app/services/transliteration_service.py|
|bs4|app/services/multilingual_pdf_processor.py|
|fastapi|app/api/auth.py, app/api/citizen_chat.py, app/api/citizen_lawyers.py|
|fitz|app/services/multilingual_pdf_processor.py, app/services/open_courts.py, app/services/pdf_processor.py|
|httpx|app/services/acquisition.py, app/services/chat_model_service.py, app/services/ecourts_service.py|
|huggingface_hub|app/services/translation_service.py, scripts/module2_opennyai.py|
|jose|app/core/jwt.py, app/middleware/auth.py|
|langdetect|app/services/multilingual_pdf_processor.py|
|loguru|app/api/multilingual_search.py, app/api/research.py, app/main.py|
|lxml|app/services/multilingual_pdf_processor.py|
|numpy|app/services/judgment_comparison_service.py, app/services/multilingual_embedding_service.py, app/services/multilingual_search_service.py|
|passlib|app/core/security.py|
|pyarrow|app/services/open_courts.py|
|pydantic|app/api/module2.py, app/api/multilingual_documents.py, app/api/translation.py|
|pydantic_settings|app/core/config.py|
|pytesseract|app/services/multilingual_pdf_processor.py|
|reportlab|app/services/legal_draft_service.py, app/services/pdf_download_service.py|
|scripts|app/services/ik_transport.py, scripts/module2_browser.py, scripts/module2_recheck.py|
|sentence_transformers|app/services/embedding_service.py, app/services/multilingual_embedding_service.py|
|sklearn|app/services/module2.py, scripts/module2_recheck.py, scripts/module2_train.py|
|sqlalchemy|app/api/auth.py, app/api/citizen_chat.py, app/api/citizen_legal_drafts.py|
|torch|app/services/module2_cpu.py, app/services/multilingual_embedding_service.py, app/services/translation_service.py|
|transformers|app/services/module2_cpu.py, app/services/translation_service.py, scripts/module2_train.py|
|uvicorn|run_local.py, scripts/module2_browser.py, scripts/verify_hybrid_browser.py|
