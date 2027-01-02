# A1.3 selection · 29 December 2026

Use [the manifest](../datasets/DATASET_MANIFEST.csv) for source, version, purpose, split counts, limitations and [file checksums](../datasets/DATASET_CHECKSUMS.csv). Source revisions describe the upstream inspection unless independently tied to local data. No task requires changing the application corpus.

|Dataset|Decision and unit of evaluation|
|---|---|
|D01 IL-PCSR|Separate prior decision and provision ranking on official candidates. Hold test labels away from retrieval.|
|D02 IL-TUR|Select L-NER, RR, LSI, PCR, SUMM and L-MT. Exclude prediction of judgment outcomes and bail. Compare task-specific metrics only.|
|D03 InLegalNER|Reuse the exact historical 100 test examples for comparability. Reserve unseen, separately authorized material for later confirmation.|
|D04 In-Abs|Reuse SUMM test and report ten document-level results as a pilot.|
|D05 MILPaC|Reuse L-MT aligned sources. Make no reverse-direction or statute-quality claim.|
|D06 Law-AI similarity|Conditional A3 candidate. No experiment without a clear licence.|
|D07 commercial|30 new intents, three per domain, with English, Tamil and Hindi formulations. Hold out from every development cycle.|

## Fixed counts and derivation

The [benchmark directory](../benchmarks/README.md) contains the selectors and blank recording templates. The [preparation script](../scripts/a1_3_prepare.py) regenerates sample pointers without running models. Rows are zero-based in the source file and order is one-based. Pin inputs by SHA-256. D03 uses original order. D04 and D05 each restart Python 3.10 random.Random(42).

- D04 uses ten without replacement from 100 complete test pairs in file order after excluding normalized train matches. Keep the summary array on the scoring side.
- D05 counts each English passage once with two target references. Require identical trimmed source text, exactly one nonempty reference per target, identical source ID prefix before slash, and no repeated normalized English. Sort by domain then source within the stated iteration order. Take 15 CCI FAQ and 15 IP. The three Acts text-only matches had conflicting IDs. No target reduction or alternate dataset.
- D07 assistant counts ten independent scenarios times three languages, 30 prompts. Retrieval counts 30 intents times three languages, 90 instances. Citation checks cover 15 unverified hypotheses. All are new drafts. Never aggregate translations as independent legal questions. The existing 24-query development pool was excluded.
- A1.5 reviewers should first resolve dates, jurisdiction and facts, independently assign relevant source IDs and pinpoint support, then adjudicate. Preserve disagreement and insufficient-evidence flags. No gold answers produced here.
