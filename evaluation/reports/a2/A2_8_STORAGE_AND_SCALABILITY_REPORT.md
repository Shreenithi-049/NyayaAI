# A2.8 • Storage and scalability

|Logical storage component|Bytes|
|---|---:|
|Raw PDFs including two quarantines|21,751,334|
|Of which admitted|20,833,409|
|A2.5 structured records|23,370,607|
|2.7.11 enrichment records|17,543,103|
|Both candidate plans and metadata checks|398,156|
|Technical validation records|250,479|
|Registry|17,698|
|Quarantine notices|816|
|Acquisition log|19,195|

The dry run reserved an estimated 850 MiB working allowance plus safety margin. Free space before downloads was 11,179,118,592 bytes. After acquisition and inline processing it was 11,132,350,464 bytes. After enrichment and verification approximately 10.35 GiB remained, roughly 2.35 GiB above the 8 GiB reserve. Measured pre-seal workspace size including ledger, index and lock was 63,453,859 bytes (60.51 MiB). The final checksum manifest adds a small amount. Measurements are logical bytes. Machine free space fluctuates with other activity.

At approximately 0.605 MiB per admitted judgment including observed overhead and quarantines, another 760 admissions would require about 460 MiB and 20 minutes at the observed 1.58 seconds per admission. This is a linear planning estimate. It excludes review, additional metadata, future indexes, backups, protocol changes and slower sources. Large opinions and different quarantine rates can materially increase demand. The current disk permits further controlled batches at this observed rate. Recheck each batch, account for temporary storage and avoid exhausting headroom. No additional budget has been allocated.
