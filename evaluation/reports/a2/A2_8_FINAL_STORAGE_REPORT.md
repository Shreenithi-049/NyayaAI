# Pass 2 storage and timing

Pre-seal snapshot in logical bytes. Pass 2 data 521.42 MiB plus 2.36 MiB of reports and utilities. Combined 523.78 MiB against 1,024 MiB, with under 1 MiB left to write for this report and final seal. Batch 01 and pilot storage excluded. 9.818 GiB free against 8 GiB reserve. Initial projection 760 MiB plus 48 MiB buffer. Actual marginal cost 0.689 MiB per admission. Temporary writes included in workspace guards. Peak temporary usage was not sampled continuously. Raw storage includes retained quarantines.

|Stage|Bytes|MiB|
|---|---:|---:|
|raw|205,313,983|195.80|
|processed|202,040,903|192.68|
|enriched|128,217,682|122.28|
|validation|1,816,601|1.73|
|logs|105,765|0.10|
|registry|103,612|0.10|
|quarantine|343|0.00|
|metadata|2,235,443|2.13|
|derived|4,063,203|3.87|
|manifests_ledgers_and_other|2,852,188|2.72|

Pass 2 PDF acquisitions including processing 885.72 s, of which technical processing 384.48 s. Enrichment 293.67 s. Summed non-overlapping measured stages 1179.39 s, excluding preflights, audits, reporting and idle time. Batch 01 separately measured 108.00 s including processing plus 49.83 s enrichment.
