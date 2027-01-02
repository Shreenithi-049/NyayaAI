# A2.7.13 • Conditional acceptance record

**Decision — CONDITIONALLY_COMPLETE_TECHNICAL.** The following checks support a restricted handoff.

|Condition|Evidence|
|---|---|
|Regression gate|One complete offline discovery run, 113 passed, zero failures, 7.018 s.|
|Baseline preservation|A2.5 and A2.6 manifest digests matched. All 140 identities and A2.5 output to A2.6 input hash pointers reconciled. Pilot manifest and eleven supporting hashes matched.|
|Development preservation|All 70 development PDFs, A2.5 inputs, 2.6.1 baselines and 2.7.11 outputs matched recorded hashes. The corrected selection and versioned code pins matched.|
|Evidence integrity|The development diagnostic rerun checked page slices, statuses, duplicate continuity, relationship endpoints and fixed candidate hashes. Its CSV matched the archived metrics.|
|Independent forms|All 31 tracked original, AI-assisted and V4 development CSV hashes matched the pre-comparison inventory. The 60 V4 task rows and inventory remain blank.|
|Held-out protection|Verified the locked membership commitment by complement. No held-out workspace or document payload was opened. File-level confirmation of held-out worksheets remains with the independent custodian. No inference of unchanged bytes from the membership digest.|
|Evaluation readiness|Lock reconstruction matched the trusted digest. Earlier aligned development exports and current regression results establish technical readiness only.|
|Outstanding risks|Recorded in the [deferred register](A2_7_DEFERRED_WORK_REGISTER.csv). No approvals inferred.|
|Production gate|Original manifest shows 0/140 accepted and 0/140 retrieval eligible. The overlapping corrected release shows 0/70 on both measures.|

## SHA256 pins

- A2.5 handoff — bfffcdf7a326a89fb78cd7dacfcfecbe6614622f06997461efa4b564a539f144
- A2.6 handoff — 787f4f986143b4417e7224fd9e003bb06b1c2b1b6ab219f54ec73232c530a2e6
- Corrected development release — f0835f08b93e4a72d1d2e4f9638c432e8040369b7a78e85f8d62e0bf1de54bf3
- Paired lock — 9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853

No critical mismatch was observed within the permitted audit scope. A later integrity failure suspends the handoff until investigated. Independent evaluation and professional legal validation remain PENDING. Workspace separation requires independent filesystem custody.
