# Local availability and integrity

Examined 488 physical dataset files totalling 645,396,845 bytes. [Checksum index](../datasets/DATASET_CHECKSUMS.csv) adds three original D07 input CSVs. The 24 IL-TUR files include D04 and D05. Counts across manifest rows are therefore non-additive. No files moved, extracted or reacquired. No standalone MiLPAC or In-Abs filename discovered in the scoped workspace search. No PDF, JSONL, Markdown or checkpoint files under the four dataset folders. Separate Phase I converted JSONL, models and diagnostic reports remain outside this count.

## Parquet

All 28 Parquets decoded in batches and passed Arrow structural validation. Local names and byte sizes matched the public upstream trees for all 28. Gated upstream object hashes were masked. This does not prove byte identity or annotation correctness.

|Folder under evaluation/datasets|Train|Dev|Test or supplied sets|Checks|
|---|---:|---:|---|---|
|IL-PCSR|missing|627|627|3,183 precedent and 936 statute candidates. Each query split has 627 nonempty statute sets and 626 nonempty precedent sets. All referenced IDs resolve within type.|
|IL-TUR/lner|—|—|35 × 3 folds|105 documents, text and nested start/end/label spans|
|IL-TUR/rr|80|10|10|CL sentences 10,593/1,396/1,339 and IT 6,252/746/858. Total 21,184. Expert fields present.|
|IL-TUR/lsi|42,750|10,181|13,019|100 separate statute entries|
|IL-TUR/pcr|827|118|237|Corresponding candidates 4,320/1,023/1,727|
|IL-TUR/summ|7,030|—|100|Document and reference sentence lists, IDs and token counts|
|IL-TUR/lmt|—|—|6,516 directional pairs|Domain partitions below|

English is the source. Counts are translation rows, not unique English passages.

|Subset|BN|GU|HI|ML|MR|OR|PA|TA|TE|Total|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|acts|739|316|706|443|578|256|261|418|319|4036|
|cci_faq|365|0|365|0|365|0|0|365|0|1460|
|ip|110|114|114|114|114|114|114|114|112|1020|

Strict three-way eligible counts in selection order were 0, 362 and 114. Selected 30 from the latter two.

## Indian Legal NER

All three original ZIPs passed CRC. Each pair of extracted JSON files matched its archive members byte for byte. Six AppleDouble sidecars excluded. Judgment/preamble counts were 9,435/1,560 train, 949/125 dev and 4,060/441 test. First annotation result arrays carry character offsets and labels. Bounds and optional text comparisons showed zero discrepancies. Labels observed were CASE_NUMBER, COURT, DATE, GPE, JUDGE, LAWYER, ORG, OTHER_PERSON, PETITIONER, PRECEDENT, PROVISION, RESPONDENT, STATUTE and WITNESS. No new extraction was needed.

## law AI document similarity repository

445 files include test.zip and validation.zip, 153 and 143 ordinary TXT files respectively in existing extracted trees, two ordinary similarity_scores.csv files and 145 metadata sidecars. ZIP sizes of 969,516 and 2,185,951 bytes matched the public repository listing. Opaque file hashes only. No contents decoded, scores counted or archive membership validated. Missing README and licence tracked [here](../datasets/MISSING_DATASETS_AND_FILES.md).

## D07

The existing benchmarks directory had no sample files. New original CSVs, separate selector manifests and blank test forms are catalogued in [benchmark instructions](../benchmarks/README.md). There are no generated predictions in these inputs.
