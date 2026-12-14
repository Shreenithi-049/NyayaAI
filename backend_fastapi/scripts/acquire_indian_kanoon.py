"""Run from backend_fastapi with python -m scripts.acquire_indian_kanoon."""
import argparse
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import re
import sqlite3
import sys

import httpx

from app.services.acquisition import Acquisition, DEFAULT_SCOPES, Pause, Provider, exclusive, plan_spec, query_for


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--all-dates", action="store_true", help="Omit date filters for sources without dates")
    parser.add_argument("--court", action="append", help="Repeat a provider doctypes identifier")
    parser.add_argument("--query", action="append", help="Independent public search phrase, repeatable")
    parser.add_argument("--budget-paise", type=int, default=0, help="Cumulative per-plan estimate")
    parser.add_argument("--interval", type=float, default=2)
    parser.add_argument("--refresh", help="Named revalidation pass. Reuse the same name for retries")
    parser.add_argument("--retry-unavailable", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true", help="Enable paid requests and repository writes")
    mode.add_argument("--status", action="store_true")
    args = parser.parse_args()
    if args.all_dates:
        if args.start or args.end:
            parser.error("Use --all-dates or a date interval, not both")
    elif not args.start or not args.end or args.start > args.end or args.start.year < 2:
        parser.error("Invalid date interval")
    courts = args.court or ([] if args.query else DEFAULT_SCOPES)
    if any(not re.fullmatch(r"[a-z0-9_]+", court) for court in courts):
        parser.error("Use individual provider court or group codes")
    phrases = [" ".join(q.split()) for q in args.query or []]
    if any(not q or re.search(r"\b(?:fromdate|todate):", q, re.I) for q in phrases):
        parser.error("Supply a nonempty phrase and use --start and --end for dates")
    scopes = [f"doctypes:{court}" for court in courts] + phrases
    if not args.execute and not args.status:
        print(json.dumps({"mode": "preview", "refresh": args.refresh, "queries": [
            query_for(s, args.start, args.end) for s in scopes]}, indent=2))
        return 0

    from app.core.database import SessionLocal, engine
    from app.core.config import get_settings
    if engine.url.get_backend_name() != "sqlite" or not engine.url.database:
        parser.error("This worker requires the project's file-backed SQLite repository")
    path = Path(engine.url.database).resolve()
    if not path.is_file():
        parser.error("Existing repository missing. Run from backend_fastapi")
    checkpoint = path.with_name(path.name + ".acquisition.db")
    if args.status:
        if not checkpoint.exists():
            print("No checkpoint")
            return 0
        with closing(sqlite3.connect(checkpoint.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            spec = plan_spec(args.start, args.end, scopes, args.refresh)
            row = db.execute("SELECT * FROM plans WHERE spec=?", (spec,)).fetchone()
            if not row:
                print("No matching plan")
                return 0
            print(json.dumps(dict(row), indent=2))
            for table in ("windows", "items"):
                print(table, dict(db.execute(f"SELECT state,count(*) FROM {table} WHERE plan=? GROUP BY state", (row["id"],))))
            for item in db.execute("SELECT scope,lo,hi,page,seen,total,state FROM windows WHERE plan=? AND state IN ('pending','unresolved')", (row["id"],)):
                print(dict(item))
            for item in db.execute("SELECT tid,note FROM items WHERE plan=? AND state='unavailable'", (row["id"],)):
                print(dict(item))
            return 0
    if args.budget_paise <= 0 or not args.interval >= 1:
        parser.error("Execution needs a positive budget and a minimum one-second interval")
    token = get_settings().INDIAN_KANOON_API_TOKEN
    if not token.strip():
        parser.error("Missing INDIAN_KANOON_API_TOKEN")
    from app.services.acquisition_repository import Repository
    with exclusive(checkpoint), closing(sqlite3.connect(checkpoint)) as db, httpx.Client(timeout=30) as client:
        job = Acquisition(db, Provider(client, token, args.interval), Repository(SessionLocal),
                          args.start, args.end, scopes, args.budget_paise, args.refresh)
        try:
            status = job.run(args.retry_unavailable)
        finally:
            print(json.dumps(job.status(), indent=2))
        return 0 if status["state"] == "finished" else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Pause as exc:
        sys.exit(str(exc))
