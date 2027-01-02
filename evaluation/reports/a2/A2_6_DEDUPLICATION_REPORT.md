# A2.6 • Identity review

All 140 PDFs and processed inputs passed hash verification. No exact PDF, whitespace-normalized content or authoritative identity duplicates were detected within the pilot. No qualifying near-duplicate, alternate-format or translation match was found. No merges, removals or canonical replacements occurred.

727 candidate comparisons included legacy identity checks against 131 candidates via read-only immutable SQLite access after database and WAL checks. Mock, debate and statutory records were outside judgment matching. Legacy PDF hashes were unavailable. Legacy overlap cannot be excluded from missing identifiers alone.

Compare source URL, CNR, neutral identifier and normalized title, court, number and date. For near matches, retain bottom 128 CRC32 hashes of five-token shingles after header filtering. Block on shared low hashes (first 24), skip blocks above 64 (none here), and estimate Jaccard on the bottom 128 of the union with at least 24 and threshold 0.72. Blocking, hash collisions, short texts and formatting variation limit sensitivity. Translation requires identity evidence plus differing explicit languages.

**One pair requires review.** 2025_5_3113_3186 and 2025_9_2368_2464 share court and docket with differing dates and similarity 0.0234. Both records refer to this single pair. Check order dates and procedural history before deciding whether they are related proceedings. Keep both identities pending.
