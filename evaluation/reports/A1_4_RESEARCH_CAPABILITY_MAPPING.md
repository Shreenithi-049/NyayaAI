# A1.4 research capability mapping

[Selected matrix](../research/literature_matrix.csv) defines P01–P10. RESEARCH_PERFORMANCE_REQUIREMENTS.md was absent in evaluation/research. [needed.md](../research/needed.md) supplies the mandatory performance objective. These are proposed comparisons and evaluation measures. No results or gains are claimed.

|Capability|Benchmark coverage|Paper links and future measures|
|---|---|---|
|Semantic retrieval|R01–R30, all language suffixes|P01 LeDSGra, P05 BGE-M3 and P04 iterative self-supervision. Compare lexical, dense and hybrid variants using macro precision@5, recall@10 and nDCG@10. Use disjoint training data for any pseudo-labels.|
|Statutory retrieval|R04–06, R10–18, R22–24, R27|P02 IL-PCSR and P07 IL-TUR. Separate provision hits from decisions. Grade provision, version and source type after independent annotation.|
|Graph-based legal retrieval|R07–09, R16–19, R25 and related citation items|P01 and P03 Network and Text. Compare text-only, graph-only and combined retrieval on identical candidates. Report missing edges and graph coverage. No D06 use pending rights.|
|Multilingual consistency|All R and A triplets, D05 orders 1–30|P05 and P07. Compare ranked authority overlap, per-language relevance and reviewer-rated preservation of conditions. Score HI and TA separately.|
|Legal entity recognition|D03 orders 1–100|P06 Indian Legal NER, P07. Exact-span precision, recall and F1 by label with historical exposure disclosed. No native-language NER sample here.|
|Citation verification|C01–C15 and their R links|P02 and P08 Legal RAG Survey. Separate existence, pinpoint accuracy, entailment and subsequent treatment. Include unsupported and uncertain outcomes.|
|Evidence grounding|R01–30, C01–15, A01–10 triplets|P08 and P10 LegalBot-EC. Count supported claims, unsupported claims and evidence gaps. A retrieved source alone cannot establish entailment.|
|Judgment summarisation|D04 test pointers 1–10|P09 PRODIGIT and P07. ROUGE-L, fixed BERTScore, and independent issue, factual, statute, outcome and unsupported-statement review.|
|Legal assistant correctness|A01–A10 in en, ta, hi|P10 and P08. Review clarifying questions, legal support, safety and uncertainty separately from successful delivery.|
|Authority and temporal applicability|All R and C IDs, especially R08–09, R16–18 and R27|P02 and P08 motivate evidence review. Check jurisdiction, decision date, authority level, effective provision and treatment. This is a project-specific extension requiring dated facts.|
|Professional usefulness|A triplets, D04 and C items, operational templates|P09, P10 and P08. Blind practitioner review of actionability, precision and review burden. Report latency and service availability separately.|

## Comparison protocol

Aim to improve on the frozen Phase I system and relevant published methods wherever compatible. Hold language set, corpus version, splits, candidate pools, cutoffs, hardware and dependency conditions constant across variants. Pair comparisons by intent or source rather than counting translations independently. Predeclare missing-result handling, confidence intervals and reviewer adjudication. Never train on the held-out inputs or labels. A paper that supplies a survey, task definition or design idea provides context, not automatically a numeric comparator.

The current sample lacks dedicated negative controls, explicit statutory-number stress cases, native NER examples and aligned Acts passages. The graph and time-sensitive checks also lack verified reference labels. Report these limits alongside any future results. No graph construction, model change, scoring or generated output belongs to this review.
