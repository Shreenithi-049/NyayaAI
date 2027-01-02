# A2.5 tests and controlled pilot

Executed offline using the existing backend Python environment

    .\backend_fastapi\venv\Scripts\python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py"

Final result **51 passed in 8.182 seconds**, comprising 35 existing corpus regression tests and 16 [processing tests](../../corpus/test_processing.py). Synthetic legal strings are fixtures only. No real judgments were used as test authorities. No network requests, new dependencies or unrelated application tests.

* Synthetic PDFs exercised readable digital input, physical numbering, blank and failed pages, corruption, encryption, low disk, cache integrity, source identity and rejection-independent processing.
* Literal tests covered Devanagari, Tamil, Bengali, NFC, control characters, rupees, citations, constitutional articles, subsections, dates, case numbers, criminal sentencing, bail, maintenance, property, consumer refunds, tax, exceptions, hyphens, tables and footnotes. Indian-script preservation was tested in Unicode strings. It does not verify embedded fonts or multilingual OCR.
* Structural cases covered repeated numbering, deterministic IDs, quotations, opinions, orders, direct page joins, retained alternating reporter material, verified folio removal and evidence failures. Future domain labels can be unknown or multiple. Tests use focused contract checks, not a full JSON Schema validator.
* After the first pilot, reporter interruptions motivated a linking rule and an additional test. One interim test run caught a doubled space adjacent to a removed control. Fixed the cleaner and reran the full suite before controlled reprocessing. The configuration guard prevented implicit reuse of the earlier output version.

## Pilot gate

After the offline suite and full input dry run, selected ten by year, historical outcome and page-length distribution. Revised candidate ranks were 40, 41, 42, 44, 50, 60, 64, 85, 86 and 129. Five cases per year included five provisional, three uncertain and two previously rejected records. Lengths ranged from 4 to 166 pages. No general legal domains were assigned.

The initial extraction matched all 304 expected pages and 115 historical evidence passages. It revealed header interruptions. The refined run deliberately replaced only the ten derived pilot files. Version 2.5.2 processed the same ten in 3.9682 document seconds. All 3,237 mapped units, 12,752 eligible lines and 115 evidence references passed. There were 146 possible continuation links. One embedded control warning was retained with its raw text. No unaccounted text loss or OCR flags. The pilot resume reused ten checksummed files with zero pending.

Only after these checks the remaining 130 ran in thirteen sequential batches of ten. A final execution reused all 140 with zero pending. Checkpoint verification found one current file per source, matching output hashes, all original screening outcomes preserved and all legal review statuses unreviewed. The log retains the ten superseded pilot processing events. Count current manifest identities only.
