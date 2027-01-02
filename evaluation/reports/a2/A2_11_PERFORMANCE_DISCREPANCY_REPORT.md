# Why the pilot took five hours

The dominant delay coincides with Windows sleep and resume. System Power-Troubleshooter event 1 gives SleepTime 2027-01-02T07:41:56.1236508Z and WakeTime 12:24:46.1992973Z, a 16,970.076 s interval. Kernel-Power 42 at 13:11:59 IST supports entry. Event 107 is stamped 13:12:02 IST, so the estimate uses the explicit UTC pair and independent sampling gap. No settings changed.

The monitor went silent from 2027-01-02T07:42:00.133923+00:00 to 2027-01-02T12:24:45.919633+00:00 (16965.786 s). This falls inside a single 1,449-token BGE call lasting 17,004.607 s. Subtracting the power interval leaves about 34.53 s for that call. Sampling boundaries and power timestamps differ by several seconds. This is an awake elapsed proxy. CPU-active time is unavailable. No evidence establishes the cause of slower post-wake calls or supports attributing them to paging or throttling.

CSV line IDs follow JSONL line numbers. Samples before start belong to the approaching run by adjacency. The historical monitor started before input verification. Resource values are bytes. Chunk indices follow validated SQLite order. Times are UTC. BGE seconds cover encode including internal tokenization. MiniLM seconds also include validation and commit. No independent legacy tokenization, commit or validation timers exist. No retries, runner failures or interruption events were logged.

## Trial from 2027-01-02T07:22:50.698231+00:00 to 2027-01-02T07:24:20.229263+00:00

Logged 89.531 s. Model loads [('bge', 37.73945870000034), ('mini', 0.2899536999998418)]. BGE 3 calls totaled 46.542 s and MiniLM 1 calls totaled 0.226 s. Combined 46.768 s. Remaining logged time after loads and calls 4.734 s includes preparation and uninstrumented overhead. 3,923 BGE tokens.

33 samples at nominal 3 s intervals, observed min/median/max 3.002/3.011/3.440 s. Minimum available RAM 7.872 GiB, peak working set 1.884 GiB. Free disk start/min/end 11.199/11.198/11.198 GiB reflects all system activity. DB grew 49152 to 237568 bytes. Max sampled temporary bytes 0.

BGE statistics in seconds with nearest-rank p95

|Basis|Mean|Median|Min|Max|p95|Tokens/s|Chunks/s|
|---|---:|---:|---:|---:|---:|---:|---:|
|Recorded|15.514|15.555|12.891|18.096|18.096|84.29|0.06446|

Document durations are sums of measured calls. MiniLM ran in a separate pass, so exact document start-to-finish times cannot be recovered.

|Stable ID prefix|Chunks|BGE s|MiniLM s|Adjusted combined s|Adjusted chunks/s (BGE)|
|---|---:|---:|---:|---:|---:|
|sc-912e4bcda43d|3|46.542|0.226|46.768|0.0645|

Logged throughput 40.210 new judgments/hour.

## Pilot from 2027-01-02T07:35:12.718420+00:00 to 2027-01-02T12:35:54.501681+00:00

Logged 18041.783 s. Model loads [('bge', 16.85675739999988), ('mini', 0.27198759999737376)]. BGE 44 calls totaled 18017.265 s and MiniLM 4 calls totaled 0.950 s. Combined 18018.214 s. Remaining logged time after loads and calls 6.440 s includes preparation and uninstrumented overhead. 61,824 BGE tokens.

361 samples at nominal 3 s intervals, observed min/median/max 3.001/3.010/16965.786 s. Minimum available RAM 6.980 GiB, peak working set 1.928 GiB. Free disk start/min/end 13.194/12.162/15.202 GiB reflects all system activity. DB grew 237568 to 2129920 bytes. Max sampled temporary bytes 0.

BGE statistics in seconds with nearest-rank p95

|Basis|Mean|Median|Min|Max|p95|Tokens/s|Chunks/s|
|---|---:|---:|---:|---:|---:|---:|---:|
|Recorded|409.483|18.673|8.402|17004.607|38.327|3.43|0.00244|
|Sleep adjusted|23.800|18.673|8.402|41.853|37.747|59.04|0.04202|

Document durations are sums of measured calls. MiniLM ran in a separate pass, so exact document start-to-finish times cannot be recovered.

|Stable ID prefix|Chunks|BGE s|MiniLM s|Adjusted combined s|Adjusted chunks/s (BGE)|
|---|---:|---:|---:|---:|---:|
|sc-780eec115c18|6|94.943|0.270|95.213|0.0632|
|sc-e067ca7cb62b|24|17474.885|0.209|505.019|0.0475|
|sc-5568e55b5e17|6|190.832|0.228|191.060|0.0314|
|sc-bb38e729da73|8|256.605|0.242|256.847|0.0312|

Logged throughput 0.798 new judgments/hour.

External 18,055.3560049 s exceeds logged time by 13.573 s outside start/finish, including possible startup, checks and shutdown. First pre-start sample precedes start by 7.970 s. Exact allocation unavailable. External throughput 0.798 judgments/hour. Sleep accounts for 93.99% of external time and is already inside BGE timing. Adjusted external 1085.280 s, logged 1071.708 s, combined calls 1048.139 s, external throughput 13.27 judgments/hour. Trial judgment reused.
