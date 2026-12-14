"""Independent daily Indian Kanoon worker. Preview unless explicitly enabled."""
import argparse
from contextlib import closing
from datetime import datetime, date, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
import logging
from pathlib import Path
import sqlite3
import time

import httpx

from app.services.acquisition import Acquisition, DEFAULT_SCOPES, Pause, Provider, exclusive

IST = timezone(timedelta(hours=5, minutes=30))
SCOPES = ["doctypes:" + code for code in DEFAULT_SCOPES]


def today():
    return datetime.now(IST).date()


def rotation(after):
    from app.core.database import SessionLocal
    from app.models.legal_document import LegalDocument as Doc
    from app.repositories.document_repository import official_source, provider_id, raw_official_source
    with SessionLocal() as session:
        rows = session.query(Doc.id, Doc.source, Doc.external_id, Doc.uploaded_by, Doc.title).filter(
            official_source(), raw_official_source()).order_by((Doc.id <= after), Doc.id).limit(10)
        return [(row.id, provider_id(row), row.title) for row in rows if provider_id(row)]


class DailyJob(Acquisition):
    def reserve(self, cost):
        # Charge retries and resumed plans against the same IST calendar day.
        day = today().isoformat()
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO daily_cost VALUES (?,0)", (day,))
            if not self.db.execute("UPDATE daily_cost SET spent=spent+? WHERE day=? AND spent+?<=?",
                                   (cost, day, cost, self.budget)).rowcount:
                raise Pause("Daily allowance exhausted")
            self.db.execute("""UPDATE plans SET spent=spent+?, requests=requests+1,
                            changed=CURRENT_TIMESTAMP WHERE id=?""", (cost, self.plan))


def retry_delay(message):
    if "Retry-After: " in message:
        value = message.split("Retry-After: ", 1)[1]
        if value.isdecimal():
            return max(3600, int(value))
        try:
            return max(3600, parsedate_to_datetime(value).timestamp() - time.time())
        except (ValueError, TypeError, OverflowError):
            return 86400
    return 3600


def tick(db, provider, sink, budget, sample=rotation):
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS daily_cost(day TEXT PRIMARY KEY, spent INTEGER);
        CREATE TABLE IF NOT EXISTS daily_runs(day TEXT PRIMARY KEY, lo TEXT, cursor INTEGER,
            state TEXT, started TEXT DEFAULT CURRENT_TIMESTAMP, changed TEXT DEFAULT CURRENT_TIMESTAMP,
            success TEXT, retry REAL DEFAULT 0, note TEXT, plan TEXT);
    """)
    day = today().isoformat()
    last = db.execute("SELECT * FROM daily_runs ORDER BY day DESC LIMIT 1").fetchone()
    if last and (last["retry"] > time.time() or
                 (last["day"] >= day and last["state"] == "finished")):
        return "idle"
    resume = last and (last["state"] in ("running", "paused") or last["day"] == day)
    if resume:
        day, lo = last["day"], last["lo"]
    else:
        base = date.fromisoformat(last["day"]) if last else date.fromisoformat(day)
        lo = (base - timedelta(days=6)).isoformat()
    job = DailyJob(db, provider, sink, date.fromisoformat(lo), date.fromisoformat(day),
                   SCOPES, budget, "daily-" + day)
    with db:
        if not resume:
            cursor = last["cursor"] if last else 0
            for cursor, tid, title in sample(cursor):
                db.execute("INSERT OR IGNORE INTO items(plan,tid,hit) VALUES(?,?,?)",
                           (job.plan, tid, json.dumps({"title": title})))
            db.execute("INSERT INTO daily_runs(day,lo,cursor,plan) VALUES(?,?,?,?)",
                       (day, lo, cursor, job.plan))
        db.execute("UPDATE daily_runs SET state='running',changed=CURRENT_TIMESTAMP WHERE day=?", (day,))
    try:
        state = job.run(retry=True)["state"]
        note = None if state == "finished" else "Inspect unresolved windows or unavailable documents"
    except Exception as exc:
        state = "paused"
        note = str(exc) if isinstance(exc, Pause) else type(exc).__name__
    with db:
        db.execute("""UPDATE daily_runs SET state=?,changed=CURRENT_TIMESTAMP,note=?,retry=?,
                   success=CASE WHEN ?='finished' THEN CURRENT_TIMESTAMP END WHERE day=?""",
                   (state, note, time.time()+retry_delay(note) if note else 0, state, day))
    if note:
        logging.warning("Daily sync %s %s: %s", day, state, note)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--execute", action="store_true")
    modes.add_argument("--status", action="store_true")
    parser.add_argument("--daily-paise", type=int, default=0)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if not args.execute and not args.status:
        print("Offline preview only. Due at 02:00 IST. Scopes", SCOPES, "Rotation limit 10")
        return 0
    from app.core.database import engine, SessionLocal
    path = Path(engine.url.database or "").resolve()
    if engine.url.get_backend_name() != "sqlite" or not path.is_file():
        parser.error("Run from backend_fastapi with an existing SQLite repository")
    checkpoint = path.with_name(path.name + ".acquisition.db")
    if args.status:
        if checkpoint.exists():
            with closing(sqlite3.connect(checkpoint.as_uri()+"?mode=ro", uri=True)) as db:
                db.row_factory = sqlite3.Row
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='daily_runs'").fetchone():
                    print("Last success UTC", db.execute("SELECT max(success) FROM daily_runs").fetchone()[0])
                    for row in db.execute("SELECT * FROM daily_runs ORDER BY day DESC LIMIT 7"):
                        print(json.dumps(dict(row)))
                    print("Estimated paise", dict(db.execute("SELECT * FROM daily_cost ORDER BY day DESC LIMIT 7")))
                    return 0
        print("No daily runs")
        return 0
    if args.daily_paise <= 0:
        parser.error("Explicit positive daily allowance required")
    from app.core.config import get_settings
    from app.services.acquisition_repository import Repository
    logging.basicConfig(level=logging.INFO)
    with httpx.Client(timeout=30) as client:
        provider = Provider(client, get_settings().INDIAN_KANOON_API_TOKEN)
        while True:
            try:
                if datetime.now(IST).hour >= 2:
                    with exclusive(checkpoint), closing(sqlite3.connect(checkpoint)) as db:
                        result = tick(db, provider, Repository(SessionLocal), args.daily_paise)
                    if result != "idle":
                        logging.info("Daily sync %s", result)
                    if args.once and result in ("partial", "paused"):
                        return 2
            except Exception as exc:
                logging.error("Daily worker failed: %s", type(exc).__name__)
                if args.once:
                    return 2
            if args.once:
                return 0
            time.sleep(300)


if __name__ == "__main__":
    raise SystemExit(main())
