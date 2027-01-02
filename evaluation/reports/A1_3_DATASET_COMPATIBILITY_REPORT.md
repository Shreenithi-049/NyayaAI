# Compatibility and scoring plan

No inference or baseline scoring performed. Use offline, immutable adapters in later stages. Keep reportable benchmark-candidate results distinct from end-to-end coverage in production.

|Task|Inputs and held-out evidence|Evaluation design|
|---|---|---|
|D01|Query text and allowed contextual features against separate statute and precedent candidate files. Exclude relevant_* fields on both sides. Check query text for embedded answers under the official protocol.|Report precedent and statute precision@5, recall@10, MRR@10 and nDCG@10 separately. Use unique IDs, fixed five-slot precision and record empty gold cases apart from positive-query ranking.|
|D02 L-NER and RR|Map span labels explicitly. Preserve sentence sequence and the CL and IT partitions. Distinguish overall labels from individual experts.|Report exact-span micro and per-class F1, sentence macro F1 by domain, fold definitions and support. Verify label ontology first.|
|D02 LSI and PCR|Use the 100-entry statute map and query-specific split candidate pools respectively.|Multilabel micro/macro F1 for LSI. Use ranking metrics for PCR. No comparison across different candidate universes without qualification.|
|D03|Official test Label Studio text, hidden exclusive-end gold offsets. Recovered 100 contain judgment excerpts only.|Replicate historical score separately from full test, including per-label boundary errors. Do not present as multilingual or independent generalization.|
|D04|Select test document arrays only in sentence order. Hide summary, token statistics, source IDs and any derived prompts carrying the answer.|ROUGE-L and BERTScore with frozen tokenizer, model revision, language and truncation log. Independently score factual correctness, issue preservation, statutory accuracy, outcome correctness, unsupported claims and missing source support. Ten cases are exploratory.|
|D05|Send a single English source independently to each target. Restrict tgt and paired target rows to scoring.|Report per-language chrF and reviewer assessment of meaning, obligations, negation, terms, entities, amounts, omissions and fluency. No Acts inference.|
|D06|[Bhattacharya et al. 2022](https://doi.org/10.1016/j.ipm.2022.103069) and [README](https://github.com/Law-AI/document-similarity) describe expert-assigned continuous similarity from 0 to 1 for two case IDs and corresponding full texts.|After authorization, use validation for configuration and test once. Compare text, citation network and hybrid on identical pairs via rank correlation, Pearson and MAE. Check graph coverage and prevent label-derived edges. No graph implemented.|
|D07|Only the query or prompt and language go to the app. Separate citation hypotheses from confirmed authority. Collect independent source IDs, dates, pinpoint references and graded relevance later.|Report ranking, translation consistency, citation existence and support separately. Include abstention, unsupported advice and unavailable responses. Group uncertainty estimates by intent.|

## Operational controls

Use [response_time.csv](../benchmarks/response_time.csv) with identical build, hardware, request set and frozen corpus. Separate cold/warm cache, log monotonic elapsed time, request failure and timeout counts, median and p95 per language. Use one cold and three warm observations per selected request. Never discard failures silently.

Use [dependency_checks.csv](../benchmarks/dependency_checks.csv) with simulated Indian Kanoon, eCourts, chat, SMTP and local translation failures. Test success, disabled, timeout, throttled, malformed and unavailable states. Expect truthful warnings, bounded retries, no confidential leakage, no fabricated authority, no background writes. No paid services. All score and operational fields remain blank.
