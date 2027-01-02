# A2.6 • Legal mentions

Deterministic English patterns and caption context produced 41,083 distinct mention IDs. Distinct values below count normalized strings per type. Namesakes, aliases and overlapping spans prevent interpreting them as unique real-world entities.

| Type | Mentions | Distinct values | Documents |
|---|---:|---:|---:|
|Provision|10432|1573|134|
|Statute|6204|660|134|
|Citation|4738|2504|140|
|Date|4665|1778|140|
|Court|2777|47|140|
|Precedent name|2686|2308|128|
|Money|2444|988|136|
|Person|1611|1093|134|
|Tribunal|1408|8|25|
|Organisation|964|541|98|
|Location|856|16|113|
|Government body|795|68|93|
|Case identifier|680|388|140|
|Judge|383|111|140|
|Party|276|273|138|
|Advocate|164|116|61|

All 41,083 surfaces matched the A2.5 page slices. IDs use document, page, offsets and type. Physical pages and lines are one-based. Offsets count Unicode code points from zero within the original page, excluding the end. Roles, locations and institutions depend on limited dictionaries and context. Quotes, broken lines and uncommon names can produce omissions and false positives.

The 32,817 uncertain structural boundaries do not define official paragraphs. Of the A2.5 units, 11,723 carry running-header labels. Exclusion requires corroborating folio/header information. Retain doubtful text with warnings. Later review should compare recurrent headers across pages and inspect interrupted captions and paragraphs before any correction.

## Local model assessment

The installed OpenNyAI BERT token classifier under backend_fastapi/module2_local/opennyai-760ae7d1/ner has 90,317,988 bytes of weights. Its configuration covers CASE_NUMBER, COURT, DATE, GPE, JUDGE, LAWYER, ORG, OTHER_PERSON, PETITIONER, PRECEDENT, PROVISION, RESPONDENT, STATUTE and WITNESS. The existing CPU wrapper uses 256-token windows with stride 48. Model licensing, multilingual performance and full-corpus runtime remain unverified. No model was loaded. Production persistence and capped citation extraction were excluded. All results here are rule outputs.
