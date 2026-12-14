"""Resumable Indian Kanoon discovery. No imports, network or jobs at application startup."""
from contextlib import contextmanager
from datetime import date, timedelta
import hashlib
import json
import re
import sqlite3
import time

import httpx

PAGE_LIMIT = 1000
DEFAULT_SCOPES = ("supremecourt", "highcourts", "tribunals", "judgments", "laws")


class Pause(Exception):
    """Retry with the same plan after resolving the reported condition."""


class Unavailable(Exception):
    """One provider ID could not be retrieved."""


@contextmanager
def exclusive(path):
    """Separate SQLite lock released by the OS on worker exit, including a crash."""
    lock = sqlite3.connect(str(path) + ".lock.db", timeout=0)
    try:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise Pause("Another acquisition worker holds the repository lock") from exc
        yield
    finally:
        lock.close()


def plan_spec(start, end, scopes, refresh=None):
    if (start is None) != (end is None) or (start and start > end) or not scopes:
        raise ValueError("Invalid acquisition scope")
    spec = [start.isoformat() if start else "", end.isoformat() if end else "", sorted(set(scopes))]
    if refresh:
        spec.append({"refresh": refresh})
    return json.dumps(spec)


def query_for(scope, start, end):
    if start is None:
        return scope
    # Include the preceding boundary to tolerate exclusive fromdate implementations.
    lower = start - timedelta(days=1) if start > date.min else start
    return f"{scope} fromdate:{lower:%d-%m-%Y} todate:{end:%d-%m-%Y}"


def parse_page(data, offset):
    if not isinstance(data, dict) or data.get("error"):
        raise Pause("Invalid search response")
    rows = data.get("docs", [])
    found = str(data.get("found", "")).strip()
    if found.lower() == "no matching results" and rows == [] and offset == 0:
        return [], 0
    match = re.fullmatch(r"(\d+)\s*-\s*(\d+)\s+of\s+(\d+)", found.replace(",", ""), re.I)
    if not match or not isinstance(rows, list) or not rows:
        raise Pause("Unrecognized search range. Check provider response before resuming")
    first, last, total = map(int, match.groups())
    if first != offset + 1 or last - first + 1 != len(rows) or last > total:
        raise Pause("Discontinuous search page. No cursor advanced")
    if any(not isinstance(row, dict) or not re.fullmatch(r"[1-9][0-9]*", str(row.get("tid"))) for row in rows):
        raise Pause("Missing or invalid provider ID")
    return rows, total


class Provider:
    def __init__(self, client, token, interval=2.0):
        if not token.strip() or not interval >= 1:
            raise ValueError("Token and at least one second between requests required")
        self.client, self.token, self.interval = client, token.strip(), interval
        self.next_call = 0

    def post(self, path, data, reserve):
        for attempt in range(3):
            time.sleep(max(0, self.next_call - time.monotonic()))
            reserve(50 if path == "search/" else 20)
            self.next_call = time.monotonic() + self.interval
            try:
                response = self.client.post("https://api.indiankanoon.org/" + path,
                                            headers={"Authorization": "Token " + self.token}, data=data)
            except httpx.RequestError as exc:
                reason = type(exc).__name__
            else:
                status = response.status_code
                if status == 200:
                    try:
                        return response.json()
                    except ValueError:
                        raise Pause("Invalid provider JSON") from None
                if status in (404, 410) and path.startswith("doc/"):
                    raise Unavailable(f"HTTP {status}")
                if status == 429 or response.headers.get("retry-after"):
                    raise Pause(f"HTTP {status}. Respect Retry-After: {response.headers.get('retry-after', 'check provider')}")
                if status < 500 and status != 408:
                    raise Pause(f"Provider HTTP {status}. Check access and prepaid balance")
                reason = f"HTTP {status}"
            if attempt < 2:
                time.sleep(2 ** attempt)
        raise Pause(f"Provider unreachable ({reason})")


SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
 id TEXT PRIMARY KEY, spec TEXT NOT NULL, spent INTEGER DEFAULT 0, requests INTEGER DEFAULT 0,
 state TEXT DEFAULT 'ready', note TEXT, changed TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS windows (
 id INTEGER PRIMARY KEY, plan TEXT, scope TEXT, lo TEXT, hi TEXT,
 page INTEGER DEFAULT 0, seen INTEGER DEFAULT 0, total INTEGER, state TEXT DEFAULT 'pending',
 UNIQUE(plan,scope,lo,hi)
);
CREATE INDEX IF NOT EXISTS next_window ON windows(plan,state,hi DESC,id);
CREATE TABLE IF NOT EXISTS duplicate_counts (
 plan TEXT PRIMARY KEY, skipped INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
 plan TEXT, tid TEXT, hit TEXT, body TEXT, state TEXT DEFAULT 'pending', note TEXT,
 PRIMARY KEY(plan,tid)
);
CREATE INDEX IF NOT EXISTS next_item ON items(plan,state);
"""


class Acquisition:
    def __init__(self, db, provider, sink, start, end, scopes, budget, refresh=None):
        if budget < 0:
            raise ValueError("Invalid plan")
        self.db, self.provider, self.sink, self.budget = db, provider, sink, budget
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        self.refresh = refresh
        spec = plan_spec(start, end, scopes, refresh)
        self.plan = hashlib.sha256(spec.encode()).hexdigest()
        with db:
            db.execute("INSERT OR IGNORE INTO plans(id,spec) VALUES(?,?)", (self.plan, spec))
            for scope in dict.fromkeys(scopes):
                self.window(scope, start, end)

    def window(self, scope, lo, hi):
        self.db.execute("INSERT OR IGNORE INTO windows(plan,scope,lo,hi) VALUES(?,?,?,?)",
                        (self.plan, scope, lo.isoformat() if lo else "", hi.isoformat() if hi else ""))

    def reserve(self, cost):
        # Commit before transport. A timeout may still have incurred a charge.
        with self.db:
            row = self.db.execute("""UPDATE plans SET spent=spent+?, requests=requests+1,
                changed=CURRENT_TIMESTAMP WHERE id=? AND spent+?<=?""",
                                  (cost, self.plan, cost, self.budget))
            if not row.rowcount:
                raise Pause("Plan budget reached. Resume with a higher cumulative allowance")

    def discover(self, w):
        lo, hi = (date.fromisoformat(w[k]) if w[k] else None for k in ("lo", "hi"))
        request = {"formInput": query_for(w["scope"], lo, hi), "pagenum": w["page"]}
        rows, total = parse_page(self.provider.post("search/", request, self.reserve), w["seen"])
        seen, page = w["seen"] + len(rows), w["page"] + 1
        if w["total"] is not None and w["total"] != total:
            # Preserve evidence of drift even if the count later returns to its original value.
            with self.db:
                self.db.execute("UPDATE windows SET total=-1 WHERE id=?", (w["id"],))
        state = "done" if seen == total else "pending"
        with self.db:
            if total > len(rows) * PAGE_LIMIT and page == 1 and lo and lo < hi:
                mid = lo + (hi - lo) // 2
                self.window(w["scope"], lo, mid)
                self.window(w["scope"], mid + timedelta(days=1), hi)
                state = "split"
            elif state == "pending" and page >= PAGE_LIMIT:
                state = "unresolved"
            elif state == "done" and w["total"] is not None and w["total"] != total:
                state = "unresolved"
            # Persist every discovered ID, including the first page of a split window.
            for row in rows:
                hit = {k: row.get(k) for k in ("title", "docsource", "publishdate", "citation")}
                inserted = self.db.execute("INSERT OR IGNORE INTO items(plan,tid,hit) VALUES(?,?,?)",
                                (self.plan, str(row["tid"]), json.dumps(hit)))
                if not inserted.rowcount:
                    self.db.execute("""INSERT INTO duplicate_counts(plan,skipped) VALUES(?,1)
                                      ON CONFLICT(plan) DO UPDATE SET skipped=skipped+1""", (self.plan,))
            self.db.execute("""UPDATE windows SET state=?,page=?,seen=?,total=coalesce(total,?)
                            WHERE id=?""", (state, page, seen, total, w["id"]))

    def acquire(self, item):
        tid = item["tid"]
        note = None
        try:
            if not self.refresh and self.sink.exists(tid):
                state = "existing"
            else:
                if item["body"]:
                    body = json.loads(item["body"])
                else:
                    body = self.provider.post(f"doc/{tid}/", {}, self.reserve)
                    if not isinstance(body, dict) or body.get("error"):
                        raise Pause("Provider returned a document error")
                    if str(body.get("tid", tid)) != tid:
                        raise Pause("Provider returned an unexpected document ID")
                    if not isinstance(body.get("doc"), str) or not body["doc"].strip():
                        raise Unavailable("Missing full text")
                    with self.db:
                        self.db.execute("UPDATE items SET body=? WHERE plan=? AND tid=?",
                                        (json.dumps(body), self.plan, tid))
                state = self.sink.save(tid, json.loads(item["hit"]), body)
        except Unavailable as exc:
            state, note = "unavailable", str(exc)
        with self.db:
            self.db.execute("UPDATE items SET state=?,note=?,body=NULL WHERE plan=? AND tid=?",
                            (state, note, self.plan, tid))

    def status(self):
        info = dict(self.db.execute("SELECT * FROM plans WHERE id=?", (self.plan,)).fetchone())
        for table in ("windows", "items"):
            info[table] = dict(self.db.execute(
                f"SELECT state,count(*) FROM {table} WHERE plan=? GROUP BY state", (self.plan,)))
        return info

    def mark(self, state, note=None):
        with self.db:
            self.db.execute("UPDATE plans SET state=?,note=?,changed=CURRENT_TIMESTAMP WHERE id=?",
                            (state, note, self.plan))

    def run(self, retry=False):
        if retry:
            with self.db:
                self.db.execute("UPDATE items SET state='pending' WHERE plan=? AND state='unavailable'", (self.plan,))
        self.mark("running")
        try:
            while True:
                item = self.db.execute("SELECT * FROM items WHERE plan=? AND state='pending' LIMIT 1",
                                       (self.plan,)).fetchone()
                if item:
                    self.acquire(item)
                    continue
                window = self.db.execute("""SELECT * FROM windows WHERE plan=? AND state='pending'
                         ORDER BY hi DESC,id LIMIT 1""", (self.plan,)).fetchone()
                if not window:
                    break
                self.discover(window)
        except (Exception, KeyboardInterrupt) as exc:
            self.mark("paused", str(exc) if isinstance(exc, Pause) else type(exc).__name__)
            raise
        info = self.status()
        self.mark("partial" if "unavailable" in info["items"] or "unresolved" in info["windows"] else "finished")
        return self.status()
