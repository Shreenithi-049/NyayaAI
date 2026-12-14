"""Bounded interactive transport, separate from the explicitly invoked acquisition worker."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import threading
import time
from collections import OrderedDict

import httpx

from app.core.config import get_settings

COST = {"search": 50, "doc": 20, "origdoc": 50, "docmeta": 2, "docfragment": 5}
_lock = threading.Lock()
_recent = OrderedDict()
_next = 0.0


class SourceUnavailable(RuntimeError):
    pass


def allowance():
    return max(0, int(os.getenv("IK_INTERACTIVE_BUDGET_PAISE", "0")))


def ledger_path():
    return Path(__file__).resolve().parents[2] / "ik-interactive.db"


def reserve(endpoint):
    cap = allowance()
    if cap == 0:
        raise SourceUnavailable("liveDisabled")
    with closing(sqlite3.connect(ledger_path(), timeout=10)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS charges(id INTEGER PRIMARY KEY, kind TEXT, paise INTEGER, at TEXT DEFAULT CURRENT_TIMESTAMP)")
        db.execute("BEGIN IMMEDIATE")
        spent = db.execute("SELECT coalesce(sum(paise),0) FROM charges").fetchone()[0]
        if spent + COST[endpoint] > cap:
            raise SourceUnavailable("budgetReached")
        db.execute("INSERT INTO charges(kind,paise) VALUES(?,?)", (endpoint, COST[endpoint]))


def request(path, fields=None):
    global _next
    token = get_settings().INDIAN_KANOON_API_TOKEN.strip()
    if not token or not allowance():
        raise SourceUnavailable("liveDisabled")
    endpoint = path.split("/")[0]
    key = (path, tuple(sorted((fields or {}).items())))
    with _lock:
        cached = _recent.get(key)
        if cached and time.monotonic() < cached[0]:
            return cached[1]
        if _next - time.monotonic() > 3:
            raise SourceUnavailable("sourceUnavailable")
        time.sleep(max(0, _next-time.monotonic()))
        try:
            reserve(endpoint)
            _next = time.monotonic() + 2
            response = httpx.post("https://api.indiankanoon.org/"+path,
                                  headers={"Authorization": "Token "+token, "Accept": "application/json"},
                                  data=fields, timeout=httpx.Timeout(20,connect=6))
            if response.status_code == 429 or "retry-after" in response.headers:
                from scripts.daily_sync import retry_delay
                _next = time.monotonic() + retry_delay("Retry-After: "+response.headers.get("retry-after", ""))
                raise SourceUnavailable("sourceUnavailable")
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload,dict) or payload.get("error"):
                raise SourceUnavailable("sourceUnavailable")
        except (httpx.HTTPError, ValueError, sqlite3.Error):
            raise SourceUnavailable("sourceUnavailable") from None
        # Only reuse public results briefly between UI calls. Never cache requests to private analysis.
        _recent[key] = (time.monotonic() + (120 if endpoint == "search" else 600), payload)
        while len(_recent) > 30:
            _recent.popitem(last=False)
        return payload
