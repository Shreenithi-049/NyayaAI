# OpenNyAI evaluation on 15 December 2026

| CPU test replay | Support | Results | Time |
|---|---|---|---|
| [NER](results/cpu-ner-test.json) | 4,501 examples, 13,365 gold spans | Micro precision 72.43%, recall 83.46%, F1 77.56%, macro F1 76.34% | 280.52 s |
| [Roles](results/cpu-roles-test.json) | 4,066 segments | Accuracy 66.67%, macro F1 50.98%, weighted F1 65.15% | 125.76 s |

CPU replay reproduced exported scores and role confusion counts. ARG_RESPONDENT and PRE_NOT_RELIED scored zero F1. The latter has one test example. RATIO F1 was about 0.07. Treat reasons and precedent treatment as especially unreliable.

The [two-thread benchmark](results/cpu-opennyai-batched.json) used 100 passages, 17,324 characters and batches up to eight. Cold latency was 29.93 s including imports. Repeat passes took 8.45 and 7.75 s. Peak process working set was 464.89 MiB. Concurrent load varied. This excludes the rest of the application, OCR and translation.

[API regression](results/document-review.json) checked three real held-out judgments (indices 5, 44 and 34), source offsets and final decisions. All three located a decision in the annotated ruling after an inline ORDER boundary fix. Calls took 30.63, 3.31 and 3.89 s. An image-only PDF of a ruling excerpt passed private OCR and examination without creating a document record. These selected cases guided fixes and cannot establish general accuracy.

[OCR samples](results/ocr-check.json) used one rendered sentence per language at 200 DPI. English and Hindi matched exactly. Tamil retained spacing but misread characters in two words. Natural scan accuracy remains unknown.

## Application regression checks

The production React build succeeded. The latest [live research checks](LIVE_RESEARCH.md) include 49 backend and 16 frontend tests. Headless Chrome used an isolated FastAPI server, temporary SQLite database and three synthetic accounts. Civilian, lawyer and judge flows passed login, stored examination, hybrid entity detection, explanation availability, decision lookup, contextual follow-up and an absent exhibit check. The expanded run indexed a real held-out judgment in temporary SQLite using BGE-M3. Its synthetic provider ID 987654321 differed from the local key 1. Chrome searched from each dashboard for "petition for relief". The lawyer opened View judgment, returned, searched again and selected Examine document directly. Citizen and judge used the local repository search and reader button. All three opened the explanation, facts, submissions, reasoning, decision, references and original passage, saw a model prediction and asked three questions. All three also uploaded and examined an image-only PDF from the dashboard. The synthetic title and provider metadata are for routing tests only. Forwarding multipart through the test proxy initially returned HTTP 400. Preserving the browser upload stream resolved it. These checks exercise functionality without rating answer quality or testing production authentication settings.

## Historical pilot benchmarks

The [short fixture benchmark](results/cpu-pilot.json) and [legal passage benchmark](results/cpu-legal-pilot.json) used the two existing MiniLM pilot checkpoints on Windows with two CPU threads. The first invocation includes transformer imports and model initialization. Each pass loads and releases the NER encoder before loading the roles encoder. Times include model loading and exclude FastAPI, OCR, retrieval and translation. Peak working set is measured over the whole benchmark process using Windows GetProcessMemoryInfo.

| Workload | First run | Second | Third | Peak MiB |
|---|---:|---:|---:|---:|
| 10 synthetic passages, 300 characters | 22.23 s | 1.21 s | 1.10 s | 424.17 |
| 100 English held-out passages, 17,324 characters | 22.74 s | 5.26 s | 5.35 s | 449.18 |

Both task trainers restored epoch one and ran epoch two on the synthetic fixture. A temporary archive was packed, installed in a new folder and verified byte for byte. These checks establish CPU workflow compatibility only. The current export is evaluated above.

## Earlier JURIX pilots

CPU test results from [roles](results/roles.json), [NER](results/ner.json) and [unweighted NER](results/ner_unweighted.json). Baselines use the same pretrained encoder with newly initialized heads before updates. These weak baselines do not establish superiority to other systems. Best epochs were selected by development macro F1.

| Experiment | Baseline | Fine-tuned | Test support |
|---|---:|---:|---:|
| Provision exact-span F1, unweighted | 0 | 0 | 6 spans |
| Provision exact-span F1, weighted | 0 | 0.7692 | 6 spans |
| Role accuracy | 0.0875 | 0.5250 | 80 sentences |
| Role macro F1 | 0.0646 | 0.1744 | 7 classes |

Weighted NER had 5 true positives, 2 false positives and 1 miss. Precision 0.7143, recall 0.8333. Test inference took 0.57 s. Only one label was evaluated on assistant annotations, with heavy selection bias. The same held-out cases were scored in both runs. A new blind test is required.

Role weighted F1 was 0.4423. Test inference took 4.33 s. The model classified all sentences as facts or ratio. These two classes had F1 of 0.6182 and 0.6024. Arguments, precedents, statutes and current rulings scored zero. Lower court rulings were absent from the test sample and included with zero score in macro F1. Per-class metrics, label order and confusion matrix are in the linked JSON.

### Role predictions by true class

Each symbol is one sentence from the recorded test matrix. F means predicted fact and R means predicted ratio.

```
Argument      FF RR
Facts         FFFFFFFFFFFFFFFFF RRRRRRRRRRR
Precedent     F RRRRRR
Ratio         FFFFF RRRRRRRRRRRRRRRRRRRRRRRRR
Lower court   (no test rows)
Current court FF RRR
Statute       RRRRRR
```

### End-to-end checks

The [offline verification output](results/verification.json) records model loading and a short hybrid run. It also shows erroneous reasoning labels. The pilot is not enabled by default. The rule engine has fixture checks for exact offsets, status distinctions, amounts, issue and finding links. No representative evidence recall, precision, unsupported assertion rate or question relevance score is available.

Live IndicTrans2 checks used two English sentences with Tamil and Hindi outputs, plus one native sentence per regional language translated back to English for decision extraction. Both retained their original S0 reference. The initial translation swapped plaintiff and petitioner in Tamil and appeal and petition in Hindi. A narrowly scoped term alignment corrected these cases. The final translations preserved the exhibit identifier. These examples do not demonstrate reliable translation of multi-party judgments. Hindi and Tamil grammar, negation and role accuracy still require review. The last run took about 40.6 s for the first two Tamil translations including startup and 1.7 s for Hindi. This is not a throughput benchmark.

The targeted suite passed 33 backend and 11 frontend tests. Frontend language tests use mocked API responses. The PDF boundary test uses a generated digital PDF and corrupted bytes. No live OCR, browser walkthrough, full app regression or external GPU run was performed.
