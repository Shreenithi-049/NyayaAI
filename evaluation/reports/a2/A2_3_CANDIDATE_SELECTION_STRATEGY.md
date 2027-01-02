# A2.3 selection strategy

[Selector](../../corpus/select_candidates.py) reads configured local S01 Parquet partitions in 512-row batches. It retains projected metadata in memory for ranking. Original raw_html remains in the checksum-linked source. Dates accept day-month-year and ISO dates. Preserve unknown fields as null. Reject unusable path stems. Exclude bare section numbers from default evidence.

|Primary domain|Target|Example indicators|
|---|---:|---|
|Contract|20|Contract Act, specific performance|
|Arbitration and conciliation|20|arbitration, arbitral, conciliation act|
|Commercial recovery|12|debt recovery, Negotiable Instruments Act|
|Commercial procedure|13|commercial courts act, summary suit|
|Compensation and damages|10|liquidated damages, loss of profits|
|Commercial injunctions|10|interim or permanent injunction|
|Corporate and insolvency|10|companies act, insolvency|
|Intellectual property|5|trade mark, copyright, passing off|

Case-insensitive bounded phrases are sought in title, description and both party fields. One point per matching field and configured phrase. Record each hit. A party name, generic injunction or accident compensation can mislead. No score represents a verified probability. Recheck title-only misses, statutory context and actual issues in later review.

Order by descending score with seed and document-ID digest as tie breaker. Collapse duplicate stems and flag possible aliases matching a case ID or CNR plus decision date. Review these matches before discarding potentially distinct orders. Pick the available domain with lowest selected count divided by its target, then highest available score and lexical domain key. Assign one primary domain and retain all other matches. Exhausted groups yield to others.

Reserve up to 10% of available slots for seeded zero-hit exploration, with a one-slot minimum when enabled and feasible. One contested slot favors a matched candidate. Weak titles can therefore enter without fabricated labels. If evidence is sparse the manifest may be shorter than 200. Review that shortfall before changing years or weights. Selection order is reproducible for fixed inputs and policy. Timestamps and observation hashes can change.

Only reviewed canonical judgments count toward the accepted target. No held-out queries, expected answers, benchmark labels or relevance scores inform this selection.
