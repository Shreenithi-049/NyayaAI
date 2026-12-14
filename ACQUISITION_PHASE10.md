# Phase 10 public court data

## Live results on 14 December 2026

The active repository increased from 151 to 183 canonical records. All 183 were marked indexed, with 1,383 BGE-M3 chunks, no pending or failed records and six retained legacy aliases. The existing 151 Indian Kanoon IDs are unchanged. Four Supreme Court judgments and 28 High Court judgments or orders came from Dattam Labs datasets. All 25 distinct High Courts were represented. The live count and list endpoints both returned 183 after the local API restart.

This is a partial collection. India-wide coverage cannot be inferred from the number of represented courts. The public datasets do not include all Indian Kanoon materials. No paid provider requests were made.

## Sources and attribution

- [Indian Supreme Court Judgments](https://registry.opendata.aws/indian-supreme-court-judgments/) from Dattam Labs, sourced from eCourts, accessed 14 December 2026.
- [Indian High Court Judgments](https://registry.opendata.aws/indian-high-court-judgments/) from Dattam Labs, sourced from eCourts, accessed 14 December 2026.
- [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). NyayaAI extracts and cleans PDF text, derives metadata and computes local embeddings. Original PDF links are retained. Verify quotes against those PDFs, especially for historical scans with neighboring reports or recognition errors.

The importer reads public Parquet partitions and selected PDFs directly from the two dataset buckets. No user upload paths are accepted. The live pass included Supreme Court records from 1950 and 2026 and High Court records from 2024 and 2026. Longer documents were deferred in the coverage pass, never truncated. Two unreadable files were skipped during the resumed pass. The remaining six codes were picked up after the first pass reached the disk safeguard.

## Operations

Run in backend_fastapi using the project virtual environment. The scripts use local model caches, the existing repository and no Indian Kanoon API credentials. The default runtime checks for 4 GiB free before starting and before each new PDF. The check cannot reserve space against other processes. Expect network bandwidth, CPU and temporary memory usage. The database stores extracted text and metadata, not copies of the public PDFs.

```powershell
# One rotating batch, up to three records per dataset
python -m scripts.import_open_courts --rotate --limit 3

# Historical Supreme Court pass, up to five new records per year
python -m scripts.import_open_courts --court supreme --year 1950 --through 1952 --limit 5

# Up to one additional order for each listed High Court in one year
python -m scripts.import_open_courts --court high --year 2024 --each-high-court --limit 1

# Check public worker progress
Get-Content public-courts.log -Tail 20
Get-Content nyayaai.db.public-cursor.json
```

Rotation selects the next earlier available year per dataset and wraps to the latest. It rotates the High Court code on subsequent visits to each year. This is progressive discovery, not a daily scan for every newly published judgment. The local cursor records position. Reruns read manifests again and skip already committed keys. Stable source keys, exact normalized text and matching normalized citations help suppress duplicates during public imports. Formatting differences, missing citations and later imports from other sources may still produce duplicates. Existing public source keys are not revalidated for PDF revisions. The worker uses the acquisition lock shared with Indian Kanoon. The synchronization timestamps in the dashboard refer to the separate Indian Kanoon checkpoint.

A session-only PowerShell runner was started using scripts/public_courts_daily.ps1 -WaitFirst -Limit 3. The initial wait is 24 hours. Subsequent waits begin after each pass. The script writes public-courts.log, public-courts-last.log and public-courts-errors.log after jobs start. It exits on low disk space at the start of a pass. An active import can also stop at the reserve. No Windows startup entry was installed. The first scheduled wake-up has not yet been observed.

To stop this session's runner, first verify its command line. Stopping the waiting runner does not cancel a Python batch already in progress. An active batch finishes its bounded work independently.

```powershell
$runner = Get-CimInstance Win32_Process -Filter "ProcessId=23408"
if ($runner.CommandLine -match 'public_courts_daily[.]ps1') { Stop-Process -Id $runner.ProcessId }
```

After a restart, run the following from backend_fastapi to resume in the foreground, with Ctrl+C to stop. The lock prevents duplicate runners.

```powershell
.\scripts\public_courts_daily.ps1 -Limit 3
```

## Verification

82 backend tests and 31 frontend tests passed. All 32 imported records individually passed index validation and exposed original PDF links. Reader checks on the first 30 passed. Searches for Narhari and Manikandan retrieved local IDs 163 and 164. SQLite quick_check returned ok during validation. Paid acquisition remains disabled.
