# Bounded ingestion

b1.py consumes only pinned inventory and pilot IDs. Default dry run performs no writes. Execution rechecks source PDF SHA-256, extracts pages with PyMuPDF, joins with newlines and runs isolated original clean_judgment_text, _best_text and _chunk_text function bodies. The 6,000-character windows advance by 5,500. Planned hashes and counts must match. No A2.6 predictions or corrected labels enter the indexed body. English only.

Each document transaction writes text and the complete chunk plan. Page evidence stores full physical-page offsets, raw text hash and intersecting cleaned offsets. These are page-level raw bounds, not exact raw character inversions after whitespace cleanup. Mapping uncertainty stops execution. No PDF copies. On error, the active transaction rolls back. Integrity failures produce a logical quarantine stop in logs. Review without editing pinned artifacts. Resume by replaying the same command against the same DB.
