# CPU feasibility for the eligible expansion

The 1,000-judgment research target remains intact. Of 553 provisionally eligible judgments, 548 remain after this pilot. Counts use the first N remaining rows in sealed inventory order, SHA-checked expansion PDFs and the established extraction, cleanup and chunk functions. Counts precede page mapping and any subsequent quarantine. They imply no approval.

|Additional judgments|Chunks|Adjusted calls h|Adjusted end-to-end h|Conservative h|
|---:|---:|---:|---:|---:|
|50|506|3.35|3.48|5.22|
|100|1011|6.69|6.95|10.42|
|200|1819|12.04|12.55|18.83|
|548|4882|32.31|33.72|50.59|

The proxy uses 23.7997 awake BGE seconds/chunk and 0.2375 MiniLM seconds/document including commit. End-to-end adds 9.285 seconds/document from the adjusted external residual, repeating startup at four-document cadence. Conservative adds 50% as a planning assumption. The measured five-hour run includes a long sleep. Future sleep adds calendar time separately. CPU-active time was never measured.

Compute appears possible across multiple awake sessions. Four new documents are a small sample with variable token lengths. At observed growth of 1,892,352 bytes for 44 chunks, linear growth for 4,882 chunks would be about 200 MiB before temporary files. This exceeds the pilot workspace. Review storage, session scheduling, resource monitoring and resumable batch design before authorization. No automatic expansion.
