# Corpus quality

Checked all 190 titles and metadata. Statutory titles start with Section, Article or Constitution of India. Exclude mock 1 and Lok Sabha debates 19 and 67. Remaining 131 candidates include orders. Body uses trimmed judgment_text or extracted_text. Missing includes blanks, null, unknown and N/A.

|Missing field|131 judicial candidates|56 statutory rows|
|---|---:|---:|
|title|0|0|
|case_name|22|14|
|court|0|0|
|judgment_date|31|14|
|year|0|0|
|citation|85|56|
|source|0|0|
|source_file|0|0|
|external_id|54|14|
|document_url|22|14|
|pdf_path|62|14|
|file_hash|131|56|
|extraction_method|131|56|

* Empty bodies affect 31 judicial candidates (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22, 23, 24, 25, 26, 27, 28, 121, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131) and 14 statutory rows. Descriptions may remain. The 100 populated case rows contain 5,949,381 UTF-8 bytes. Eight fall below 1,000 characters (166, 168, 169, 171, 173, 177, 186, 188). Short orders may be complete.
* No repeated case source keys. IDs 119 and 120 share trimmed text, court and date despite different provider IDs. Equal lowercase titles after stripping tags and collapsing spaces group IDs [[24, 25, 130, 131], [119, 120]]. No fuzzy adjudication. Statutory key pairs [[2, 97], [3, 96], [5, 132], [6, 133], [7, 134], [29, 41]] explain 56 rows versus 50 keys. ID 151 is a section labelled JUDGMENT. Titles 9 and 39 retain HTML.
* All 112 PDF references match local basenames. 0 of 112 failed opening, PDF header or final 1 KiB EOF checks. Page decoding untested. ID 26 has a PDF but no body. Ten JSON rows reference PDF names without pdf_path. All 32 Dattam rows lack local PDF paths.
* Inspected last 32 characters of every tenth populated case by ID (31, 59, 70, 80, 103, 115, 143, 163, 173, 183). ID 163 has garbled citation characters, 115 ends with an integrity footer and 183 with a publication question. Check original page boundaries. No OCR or corpus-wide completeness estimate.

## Commercial screening

A2_1_DOMAIN_COVERAGE.csv uses overlapping regex searches across title, first 500 acts characters and first 8,000 body characters for 99 distinct populated cases (retain 119). Dot matches newlines. No verified labels. Three or fewer hits for Contract, Arbitration and conciliation, Commercial recovery, Commercial procedure, Commercial injunction, Corporate and insolvency, Intellectual property. Compensation includes possible accident claims. Quoted authorities, missing text, late discussion and non-English terms can distort coverage. Review positives and negatives before setting quotas.
