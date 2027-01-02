# Offline evidence interface

From the repository root

~~~powershell
'{"judgment":{"query":"Dharam Singh"},"statute":{"query":"IPC","section":302},"citation":{"query":"[2023] 15 SCR 1081"}}' | & .\backend_fastapi\venv\Scripts\python.exe -B evaluation/corpus/b1_research.py
~~~

Python callers with evaluation/corpus on the import path can use b1_research.Research().search(request). Supply one or more named groups with query and optional limit from 1 to 50. Judgment mode accepts lexical, dense, id, title, number or citation. Options include start, end, court, domain and minimum corpus size. Dense requires a Python providers tuple in BGE, MiniLM order. No default model loading. Statute options include section, subsection, clause, provision and version.

Response fields include coverage, warnings and groups. Each group has status, results and unresolved references. Citation also returns candidate IDs. Each hit carries type, stable source and document or provision IDs, title, court, date, citation, statute, version, passage, page, offsets, URL, SHA-256, method, score semantics, verification and restrictions. Unknown fields are null. Scores remain local to the group. Judgment offsets refer to cleaned bodies. Spans contain page, raw page bounds, page hash and cleaned overlap bounds. Statutory offsets address original page text and citation offsets use enriched evidence coordinates.

Read-only research service for future module consumers. No production dashboard, Indian Kanoon, LLM or translation connection.
