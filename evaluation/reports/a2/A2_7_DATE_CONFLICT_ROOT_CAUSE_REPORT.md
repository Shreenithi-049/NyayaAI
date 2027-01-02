# A2.7.11 • Date and bench provenance

Three 2024 and ten 2025 development date conflicts were traced by the original document path to the S01 annual metadata.parquet files under evaluation/corpus/data/metadata/parquet. Only path and decision_date columns for selected records were queried. Both schemas store strings. The 13 raw DD-MM-YYYY values already precede the printed caption dates by one calendar day. For example R017 has 14-05-2025 in the source and 15 May 2025 before the bench.

The original date text survived into A2.5 original_metadata and A2.6 source metadata. The selection utility's normalize function uses datetime.strptime and date().isoformat(). Replaying it yielded the same calendar date as legal_rules.date_value for all 13. No epoch number, time-of-day, zone offset, or UTC conversion is present at this boundary. The extractor selects the reporter date immediately before the bracketed bench. Those dates agree with all 13 fixed proposals. No evidence of a cited or hearing date substituted here.

The discrepancy is upstream of local normalization. The provider's field meaning, serialization history and any prior timezone conversion are unknown. A blanket adjustment would be unsupported. Revised metadata.date_trace retains raw and parsed source values, null timestamp, method, caption value, source offsets and conflict flag. Decision dates remain null where contested. Seek signed judgments or authoritative docket records before adjudication.

|Task|Source|Caption|
|---|---|---|
|R017|2025-05-14|2025-05-15|
|S003|2025-05-13|2025-05-14|
|S008|2025-03-31|2025-04-01|
|S009|2025-04-03|2025-04-04|
|S011|2025-05-19|2025-05-20|
|S015|2025-08-03|2025-08-04|
|S025|2025-05-12|2025-05-13|
|S026, S028, S029|2024-12-19|2024-12-20|
|S030|2025-04-16|2025-04-17|
|S031|2025-05-05|2025-05-06|
|S032|2025-02-13|2025-02-14|

S004, S010 and S013 contain a single abbreviated Chandrachud source entry. S019, S020 and S021 contain a single expanded Gavai entry. Printed panels contain two or three names. Initials and missing co-judges defeat exact subset checks. No source field proves authorship by order. Preserve the six conflicts and separate author-note and caption evidence. Cited judges and counsel do not populate the caption bench.
