# Regression results

From evaluation/corpus ran

~~~powershell
../../backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -p 'test_*.py'
~~~

212 passed, 0 failed, 0 errors, 0 skipped in 24.269 seconds. The existing 199 tests and 13 new tests in test_b1_integration.py cover deterministic plans, ceilings, parameter parsing, path isolation, authorization rejection, temporary recovery, immutable pilot data and offline evidence groups. Synthetic fixture values exercised interruption before MiniLM without changing committed chunk timestamps or hashes. Live model execution and actual power loss remain untested. Status, progress, verification and dry planning were exercised without model loading.
