# A2.2 acquisition feasibility

31 December 2026. Evidence comes from the [access log](A2_2_ACCESS_TEST_LOG.csv), [SC README](https://github.com/vanga/indian-supreme-court-judgments), [HC README](https://github.com/vanga/indian-high-court-judgments) and static inspection of backend_fastapi/app/services/open_courts.py. No judgment bodies transferred.

## S01 and S02 ? Supreme Court

Anonymous HTTPS in ap-south-1 worked. The 2024 metadata file at s3://indian-supreme-court-judgments/metadata/parquet/year=2024/metadata.parquet returned 895,264 bytes and 782 rows. Inspected the Arrow schema and first record only. This measures one partition, without a claim of completeness.

|Requested information|Observed column|Selection value|
|---|---|---|
|Case title, petitioner, respondent|title, petitioner, respondent|Commercial vocabulary and party type are weak signals. Avoid automatic inclusion by company name.|
|Case identifier and CNR|case_id, cnr|Identity and related-case checks. Preserve separate orders.|
|Date, court and judges|decision_date, court, judge, author_judge|Stratify by date and verify authority. author_judge empty in sample row.|
|Citation and neutral citation|citation, nc_display|Preserve separately. nc_display is a possible neutral-citation display field. No explicit neutral_citation column or semantic validation.|
|Description and disposal|description, disposal_nature|Useful if substantive. Description empty in first row. Disposal cannot establish commercial relevance.|
|Languages and PDF path|available_languages, path|Choose a language and build a candidate object key. path is a stem.|
|Other|raw_html, scraped_at, year|Audit metadata. No verified issue or domain field.|

For future use, read metadata/parquet/year=YYYY/metadata.parquet in batches. Validate the stem against a filename allowlist. Form data/pdf/year=YYYY/english/{path}_EN.pdf on the same bucket. First observed stem 2024_10_108_125 mapped to [this object](https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2024/english/2024_10_108_125_EN.pdf). HEAD returned 200 and 182,719 bytes. This confirms one mapping and reported size only. Do not extrapolate naming to translations. Preserve original citation fields even if missing. The existing candidate helper falls back to case_id, which should never be interpreted as a verified citation.

## S03 and S04 ? High Courts

Unsigned Calcutta original-side 1950 metadata returned 16,216 bytes and two rows. Fields were court_code, title, description, judge, pdf_link, cnr, date_of_registration, decision_date, disposal_nature, court, raw_html and pdf_exists. The first filename included a 2022 date. Reconcile dates before assuming that partition year equals decision year. A constructed unsigned PDF HEAD returned 403. This is consistent with the maintainer's 28 December 2026 change. A 403 alone cannot prove that the object exists. Signed requests and individual JSON were not tested.

Limited listings of data/tar/year=2024/court={code}/ returned the following examples. Bench identifiers refer to paths, not a complete directory or independently verified jurisdiction map. Verify court labels from each selected partition before admission.

|Court|Code|Example bench|data.tar bytes|
|---|---|---|---:|
|Madras|33_10|hc_cis_mas|9,828,464,640|
|Madras|33_10|mdubench|6,520,238,080|
|Delhi|7_26|dhcdb|4,531,179,520|
|Bombay|27_1|hcaurdb|1,548,779,520|
|Bombay|27_1|hcbgoa|330,496,000|
|Karnataka|29_3|karnataka_bng_old|4,646,983,680|
|Calcutta|19_16|calcutta_appellate_side|4,475,770,880|
|Calcutta|19_16|calcutta_circuit_bench_at_jalpaiguri|271,380,480|

Delhi TAR HEAD confirmed public 200. No archive contents inspected. Some directories also have incremental parts and index files. A public stream could select named regular members without retaining the whole archive, but may require reading the entire stream. Byte offsets, index semantics and range support remain unverified. Do not depend on them. Defer general HC acquisition until exclusion handling and storage are ready. Consider only small relevant public partitions under a separate budget or properly authorized signed access after checking cost and permissions. Current direct anonymous PDF logic is unsuitable.

The central metadata/withheld/withheld.parquet HEAD returned 200 and 42,224 bytes. The sampled older schema lacks withheld. Never infer clearance from absence. Before any future use reconcile against current exclusions, filter flagged or restricted entries, suppress matching cached copies and derivatives from publication, and recheck before release. Hold all ambiguous orders of a matching CNR if the restricted order cannot be identified. Keep a restricted audit trail without publishing protected details. No current record was changed.
