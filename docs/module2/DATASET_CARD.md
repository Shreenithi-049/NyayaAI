# Module 2 data

## Used in the pilots

[Law-AI JURIX 2019](https://github.com/Law-AI/semantic-segmentation/tree/16d16b2c9bad824b527d4ffa3e94e029e282b133) by Bhattacharya, Paul, Ghosh, Ghosh and Wyner, *Identification of Rhetorical Roles of Sentences in Indian Legal Judgments*. Repository MIT license, copyright 2019 Law and AI, IIT Kharagpur. Retain its notice when redistributing. Data and weights stay local.

The 50 English Supreme Court judgments have 9,380 tab-separated text and role rows annotated by law students. Source text includes segmentation errors and fragments. The sample includes criminal, property and intellectual property matters. No verified commercial share, multilingual annotations or evidence relation labels. No independent annotation quality audit.

scripts/module2_jurix.py shuffles sorted filenames with seed 42, assigns 40/5/5 judgments, and keeps the first occurrence of NFKC, whitespace and case normalized text. It retains raw strings for offsets. After deduplication 7,748/661/808 sentences remain. The pilot samples up to 16 per judgment after shuffling, yielding 640/80/80. These are local partitions. Exact duplicates are filtered. Near duplicates and parallel translations require manual grouping before importing new data.

| Source label | Model | Reader |
|---|---|---|
| Facts | FAC | Facts |
| Argument | ARGUMENT | Party submissions |
| Statute | STA | Provisions |
| Precedent | PRECEDENT | Citations |
| Ratio of the decision | RATIO | Reasoning |
| Ruling by Lower Court | RLC | History |
| Ruling by Present Court | RPC | Possible ruling passages |

scripts/module2_spans.py adds assistant-selected annotations for explicit singular Section references, including associated numbers, suffixes and subsections. The source corpus does not provide NER. There are 30/3/6 spans across the partitions. This sample favors short sentences and positive examples. These annotations have no independent legal review. Do not count them as benchmark gold. The synthetic ten-row tests/module2_smoke.jsonl is only a plumbing check.

The trainer reads JSONL with group (canonical judgment ID shared by translations), split (train/dev/test), text and either role or spans. Spans are sorted non-overlapping arrays of start, exclusive end and label in Unicode code points. The trainer rejects cross-split groups and normalized duplicates. Keep all windows and translations under their parent group. Dataset hashes and label counts are in results/.

## Authorized OpenNyAI exports

The initial access denial was resolved. Authenticated downloads and local conversion succeeded for the six pinned archives. The supplied Colab export used the prepared English partitions below. Local CPU replay checked prepared file hashes and scored both complete test splits. Three role test judgments were also used for targeted pipeline regression checks. They provide no independent estimate of QA performance.

| Dataset | Revision | Raw train / dev / test | Prepared train / dev / test |
|---|---|---|---|
| [InLegalNER](https://huggingface.co/datasets/opennyaiorg/InLegalNER) | 2e32a46e6714424979db8677b39dbc0aa7e308e7 | 10995 / 1074 / 4501 | 10991 / 1065 / 4501 |
| [InRhetoricalRoles](https://huggingface.co/datasets/opennyaiorg/InRhetoricalRoles) | fc6664bae469e6c47acf253704622d593dc7465e | 247 / 30 / 50 judgments | 27289 / 2742 / 4066 segments |

The NER card specifies MIT and the roles card lists Apache 2.0. The [BUILD repository](https://github.com/Legal-NLP-EkStep/rhetorical-role-baseline#license) separately identifies CC BY-SA 4.0 for data. Verify applicable terms before reuse or redistribution. Gated content is ignored by Git. Only aggregate audits are included.

The converter reads native annotation offsets from judgment and preamble JSON inside ZIPs for NER and per-judgment JSON for roles. It retains 14 entity labels and 13 role labels. See [NER counts](results/ner-audit.json) and [role counts](results/roles-audit.json) for labels, metadata groups, hashes and exclusions. Roles cover Tax and Criminal groups. NER metadata includes civil, tax, criminal, motor vehicles and labour sources among others. Metadata prefixes can be court names. No measured commercial share is available.

NER grouping uses the Indian Kanoon ID in meta.source. Role grouping uses a normalized judgment digest because the files lack canonical IDs. Official partitions are preserved with test then dev then train precedence for exact normalized duplicates. One role development judgment had multiple annotation sets and was excluded. Blank or repeated examples were removed. No automatic near-duplicate or parallel-language detection is claimed. The two tasks are trained independently. Cross-task overlap has not been excluded for a future joint benchmark.

## Evidence review protocol

No verified evidence relation corpus was obtained. Sample legally reusable cases by court, language and dispute type, retain stable document and passage IDs, and keep parallel versions in one partition. Two legal annotators should independently mark exhibit span, type, description, submitter, stated purpose, assertion, issue, challenge, evaluation, finding, outcome and separate admissibility and reliance events. Mark explicit versus inferred links, uncertainty, conflicting mentions, and whether the original exhibit was available. Use the service event vocabulary, including insufficient and partial reliance. Record missing values separately from negative findings. Adjudicate disagreements, measure span and relation agreement and freeze an untouched test set before supervised evidence training. Include minority-language originals reviewed by fluent annotators.
