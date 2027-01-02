# A2.7.12(A) • Algorithm lock

[paired_lock.json](../../corpus/paired_lock.json) records protocol A2.7.12A-1.0, both configuration maps, adapter and evaluator hashes, dependencies and manifest paths. SHA256 of the lock is 9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853. Retain this separately in the evaluator's custody. Verification hashes the files again and compares the reconstructed configuration with the trusted lock.

|Verified artifact|SHA256|
|---|---|
|A2.5 input manifest|bfffcdf7a326a89fb78cd7dacfcfecbe6614622f06997461efa4b564a539f144|
|2.6.1 handoff|787f4f986143b4417e7224fd9e003bb06b1c2b1b6ab219f54ec73232c530a2e6|
|Development split|8078061375de90e4188767f8e972c192370a7e0d5fb3134ac2d87f61cfe8c75c|
|2.7.11 release|f0835f08b93e4a72d1d2e4f9638c432e8040369b7a78e85f8d62e0bf1de54bf3|
|Original legal rules|9bb49a9ac8a40664e1be64a50059882dfea036ac098503702e6645d9b2dab8c4|
|Corrected rules|daacb19c68f4ad87cb954e9fc61d5625357e60649166d166633dad318288ecfb|
|Corrected runner|a5f6292576ed9145a3ef08f65c64ff0af8a558396e755804ced50d43ee391f34|

Checked all seven baseline configuration entries and nine release entries. Both use taxonomy 2.6.1. Runtime is CPython 3.10.11 with the pinned Unicode version and existing httpx 0.27.0 imported through local helpers. No network service is used. Preserve exact bytes including line endings. Environment drift requires an audited new lock.

The 70 held-out document identities are bound by the digest of the complement of the development IDs in the pinned baseline manifest. No held-out workspace file was read to create the lock. The custodian must independently authenticate the actual split and anchor hashes before authorization. This is a prospective lock. It does not establish prior isolation of the source corpus.
