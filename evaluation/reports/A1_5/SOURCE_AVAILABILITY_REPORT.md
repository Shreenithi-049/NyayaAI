# Source availability

Read-only production inventory

~~~json
{
  "categories": {
    "JUDGMENT": 161,
    "ACT": 14,
    "LANDMARK_CASE": 15
  },
  "upload_pdfs": 112,
  "linked_pdfs": 112,
  "distinct_pdf_hashes": 112,
  "unreadable_or_no_first_page_text": 0,
  "act_rows_with_paths": 0,
  "seed_json_count": 3
}
~~~

Scope covers the configured local SQLite snapshot, uploaded PDFs and seed file counts. Only aggregate matches are exposed. Header mentions in individual provisions or cases are excluded from whole-Act matches. Hash equality detects exact copies only.

|ID|State|Pages|Reason or evidence|
|---|---|---:|---|
|constitution|manual||Local record 101 is a 174-page Indian Kanoon copy without an independently confirmed edition. Ministry of Social Justice robots returned 503. Obtain an official dated English consolidation.|
|ipc|downloaded|258|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|bns|downloaded|102|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|crpc|downloaded|368|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|bnss|downloaded|249|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|iea|downloaded|60|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|bsa|downloaded|47|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|mva|manual||The local header hit is a mention in the Constitution record. Delhi Transport robots returned 403. Confirm permitted access and amendment cutoff.|
|contract|downloaded|98|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|it|downloaded|50|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|cpc|downloaded|269|official catalogue and HTTPS host, PDF structure and title checked, edition pending|
|consumer|manual||Department of Consumer Affairs reproduction requires permission. Obtain a permitted Act copy and check corrigenda.|
