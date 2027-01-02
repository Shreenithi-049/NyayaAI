# A2.7.12(A) • Test results

The [12 synthetic tests](../../corpus/test_paired.py) passed. Complete offline corpus discovery passed **113/113 in 7.862 seconds**, including the prior 101 tests. No prior tests or extraction functions were modified.

Synthetic coverage includes both schemas, task and document mismatch, Unicode evidence, page and window drift, invalid reference pin, configuration drift, missing permission and credentials, registry mismatch, uncertainty, null differences, prediction-only recall prevention, version and export binding for adjudication, primary versus set agreement and deterministic comparison. An initial synthetic domain fixture lacked a domain object. The fixture was completed without changing an expected result.

The development smoke run generated both task maps in memory, 70 inputs and 60 aligned tasks per version. No independent answers, scores or comparison files were produced by that run.

|Version|Canonical development export SHA256|
|---|---|
|2.6.1|46460bbd3ebbc76d9eeabe8dc90a9ff3d876d1e77a7b26b88b9367682c7185bd|
|2.7.11|73c6ee4b36932b219de19d360a6c08dfe78f1ec51c4bf61b8c78bdf82cdefea0|

~~~powershell
$py = '.\backend_fastapi\venv\Scripts\python.exe'
$lock = '9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853'
& $py -B -m unittest discover -s evaluation/corpus -p 'test_paired.py'
& $py -B -m unittest discover -s evaluation/corpus -p 'test_*.py'
& $py -B evaluation/corpus/paired.py verify --lock $lock
& $py -B evaluation/corpus/paired.py development --lock $lock
~~~

The authorized live held-out path remains unexecuted. Synthetic tests are engineering checks only.
