# Offline regression

From evaluation/corpus ran ../../backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -p "test_*.py". Final run passed 199 tests in 11.195 seconds, 191 existing plus eight new. No model loading or inference.

test_b1_v2.py uses temporary SQLite fixtures for invalid vectors, missing MiniLM, partial state, duplicate rejection, interrupted MiniLM rollback and recovery, identity drift, run identifiers and clocks, path and resource guards, and reuse of a legacy chunk. The read-only v2 pilot check also passed. No live encoder execution, hard power-cut test or performance benchmark of v2.
