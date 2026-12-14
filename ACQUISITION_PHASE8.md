# Phase 8 repository analytics

Open **Repository statistics** above the search box on either repository page. Refresh requests a new snapshot, independent of active search filters. English, Tamil and Hindi labels are available. Times display in IST. The authenticated GET /api/documents/stats route returns the existing ApiResponse envelope.

## Counting rules

- The main database supplies a single snapshot of canonical official provider records. Private uploads and invalid provider IDs are excluded. Aliases are redundant official rows retained for legacy links.
- Indexed requires completed status, a stored document vector and contiguous active-model chunks beginning at zero. Failed means the document has failed indexing status. Other records are pending. These three counts partition acquired documents. Chunk totals include stored active-model rows with matching dimensions and a non-null vector for canonical records.
- Monitoring reads published status and index metadata. Use the Phase 6 audit to check individual vector contents and hashes. A successfully indexed provider excerpt can still lack a full judgment.
- Courts, years and categories use stored metadata, with missing values grouped separately. Latest acquisition is the maximum loaded_at among canonical records.
- Recorded duplicate skips count existing-document skips from worker items plus repeated provider hits ignored within a plan since this counter was added. This is an event count. It excludes historical repeats that were never logged and unchanged refreshes. Stored aliases are reported separately.
- Daily run state and the most recent successful completion come from the read-only acquisition checkpoint. A paused or partial run cannot advance the success time. The latest recorded state is not a process heartbeat. An absent checkpoint produces no dates and no duplicate event count. Opening statistics never creates the checkpoint or starts a job.

## Local verification on 14 December 2026

The database returned 151 acquired and indexed records, 0 pending, 0 failed, 1,349 chunks and 6 hidden aliases. The 25 court groups, 45 year groups and 3 category groups each totalled 151. Stored categories comprised 128 judgments, 15 landmark cases and 8 acts. Latest acquisition was 09:36:46 IST. No worker checkpoint was present. No live acquisition ran.
