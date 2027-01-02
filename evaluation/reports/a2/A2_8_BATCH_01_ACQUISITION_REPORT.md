# A2.8 • Batch 01 acquisition

[Indian Supreme Court Judgments on AWS](https://registry.opendata.aws/indian-supreme-court-judgments/) lists CC BY 4.0 and Dattam Labs. The [maintainer repository](https://github.com/vanga/indian-supreme-court-judgments) documents the collection. Local S01 source registry and licence matrix were consulted. Original data came through eCourts. Maintain attribution, source URL, acquisition date, licence link and notice of extraction and normalization. Individual publication, privacy and third-party rights remain pending.

The initial sandbox socket was denied. An authorized headers-only request returned HTTP 200. The final preflight verified candidate lengths of 264,438, 121,764 and 228,183 bytes. The selected manifest SHA256 is 5e09e04df480058c55e54cb13a0fa16e9e46a311e7e64674308d9c73765addca. Pilot identities and repeated metadata keys removed 153 rows and 21 more failed eligibility or sensitivity filters. Those 21 are precautionary exclusions, not established legal restrictions. Every attempted object received a length and media check before its GET. No credentials, redirects, archives or API fees.

|Counter|Result|
|---|---:|
|Candidate pool / untouched|150 / 48|
|PDF attempts / successful / failed|102 / 102 / 0|
|Partial transfers / retries / access denials on selected GETs|0 / 0 / 0|
|PDF payload received and charged|21,751,334 bytes|
|Largest file|771,433 bytes|
|Remaining attempt and byte limits|48 and 240,392,666 bytes|
|Confirmed file or text duplicates|0|
|Technical admissions / quarantines|100 / 2|

Only PDF body bytes count toward the transfer budget. The 150-attempt limit includes failed reservations. Maximum two workers, 60 s timeout, two retries for transient errors, 20 MiB individual and 250 MiB total. The 100-admission cap is exhausted. Remaining limits do not authorize more downloads.

2025 supplied 92 files, 2024 supplied seven and 2023 supplied three. See the [102-row inventory](A2_8_BATCH_01_DOCUMENT_INVENTORY.csv).
