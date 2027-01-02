# A2.7.11 • Regression checks

Before corrections 85/85 passed in 7.140 s. After corrections 101/101 passed in 8.270 s. All 16 new tests passed. No original test expectations changed.

The [focused tests](../../corpus/test_2711.py) cover Indian monetary grouping, word scales, punctuation and line wraps, ordinary words, dates and numeric contexts, Unicode names, initials, surname boundaries, contextual authors and counsel, missing dates, bench evidence, ambiguous definitions, generic references, historic and modern codes, same-section headings, conflicting instruments, relationships, multi-domain and unknown cases. During test construction the crore fixture was corrected to 25 million for 2.5 crore and the definition test was directed to the local alias occurrence on the second page. The duplicate initial/surname failure was fixed in code.

Run from the repository root. A completed run rechecks its cache. The diagnostic command reads only development proposals and output records.

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
& $py -B -m unittest discover -s evaluation/corpus -p 'test_*.py'
& $py -B evaluation/corpus/run_2711.py
& $py -B evaluation/corpus/diagnose_2711.py
~~~

The diagnostic CSV uses original and revised records. The individual occurrence rows reconcile with the summary. Development candidate SHA256 hashes are pinned in the diagnostic program. The independent evaluation utility and worksheets were unchanged. See [remaining issues](A2_7_REMAINING_DEFECT_REGISTER.csv).
