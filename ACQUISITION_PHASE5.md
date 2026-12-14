# Phase 5 daily synchronization

The independent worker is implemented and disabled by default. No live run, system task installation or paid provider request was performed. The local status check returned no daily runs.

## Offline commands

From backend_fastapi in the project virtual environment, run these commands.

```
python -m scripts.daily_sync
python -m scripts.daily_sync --status
python -m unittest discover -s tests -p test_daily_sync.py
```

The preview needs no API token. Status reads the acquisition checkpoint, showing the latest successful completion in UTC, recent runs, errors and daily estimated paise. A partial run never advances the successful completion timestamp.

## Deployment after separate spending approval

Supply INDIAN_KANOON_API_TOKEN through project settings. Use the same SQLite database, working directory and local models as the backend. With an approved positive integer limit in place of N, supervise the process below independently of FastAPI and restart it on machine boot.

```
python -m scripts.daily_sync --execute --daily-paise N
```

Alternatively add --once to that command and schedule it every five minutes with Windows Task Scheduler, using the virtual environment's python.exe and backend_fastapi as the working directory. Capture logs. Use one deployment method. Both check eligibility from 02:00 IST until midnight. The worker catches up on the next eligible poll if the machine was offline. An exclusive lock covers the entire job and also excludes manual historical acquisition. A completed day is skipped.

The allowance resets at midnight IST and covers daily worker requests across restarts and retries. The existing estimates are 50 paise per search and 20 per detail request. Verify current pricing before enabling. Manual acquisition and interactive requests have separate costs. A very low allowance can leave work perpetually behind.

## Coverage and recovery

No reliable modification feed was established from the offline integration. Each new pass searches the five Phase 3 scope groups from six days before the previous run date through today, initially seven calendar days. The existing query builder also includes the preceding boundary. Each pass revalidates up to ten rotating canonical official records without upload ownership, including older judgments. Only public provider IDs are used for detail requests. Duplicate hits share one plan item. Publication and indexing reuse Phase 4 transactions.

Date searches can miss undated or backdated additions and records outside the configured scopes. Rotation covers known IDs only. Revisions can remain undiscovered until their next visit. Use the Phase 3 historical and undated plans separately for wider coverage.

Interrupted and paused plans resume before a new pass. The API client retries transient errors. The scheduler waits at least one hour after failures, respecting longer Retry-After delays. Check persistent pauses for credentials, connectivity, provider responses, embedding errors and allowance exhaustion. Partial passes retry unavailable items during the day. Unresolved windows remain recorded for review. Inspect the plan, windows and items tables using the plan ID in daily_runs. The next date starts a fresh overlapping search after a partial pass. Keep the checkpoint across restarts.

## Offline validation

Six scheduler tests passed with simulated responses covering a missed interval, same-day suppression, revision and discovery deduplication, daily budget recovery, crash recovery, throttling and partial results. Read-only sampling returned ten distinct official IDs and advanced the cursor. Actual provider coverage and unattended execution on the host remain unverified.
