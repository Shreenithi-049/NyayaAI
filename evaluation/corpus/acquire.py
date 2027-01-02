"""Acquire only validated S01 manifest URLs. Network disabled unless --execute."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
import ssl
from threading import RLock, Event
import time
from urllib.parse import urlsplit

from common import (BASE, DATA, args, atomic, check_space, digest, exclusive, file_hash,
                    location, now, policy, read)
from select_candidates import identities, candidate


@contextmanager
def request(method, url, timeout):
    # No proxy, ambient credentials, cookies, redirect handler or automatic retry.
    conn = http.client.HTTPSConnection(urlsplit(BASE).hostname, timeout=timeout)
    try:
        conn.request(method, urlsplit(url).path, headers={"Accept-Encoding": "identity"})
        with conn.getresponse() as response:
            yield response
    finally:
        conn.close()


class Stop(Exception):
    def __init__(self, reason, status="FAILED", retry=False):
        super().__init__(reason)
        self.status, self.retry = status, retry


def headers(resp, p, head=False):
    if head and resp.status in (405, 501):
        return None
    if resp.status != 200:
        blocked = resp.status in (401, 403, 407, 429, 451) or 300 <= resp.status < 400
        raise Stop(f"http_{resp.status}", "BLOCKED" if blocked else "FAILED",
                   resp.status in (408, 500, 502, 503, 504))
    mime = resp.getheader("Content-Type", "").partition(";")[0].strip().lower()
    if (mime or not head) and mime not in ("application/pdf", "application/octet-stream"):
        raise Stop("unexpected_media", "QUARANTINED")
    if resp.getheader("Content-Encoding", "identity").lower() != "identity":
        raise Stop("encoded_body")
    size = resp.getheader("Content-Length")
    if size is None:
        return None
    if not size.isascii() or not size.isdecimal() or len(size) > 18:
        raise Stop("invalid_length")
    if int(size) > p["file_bytes"] or int(size) == 0:
        raise Stop("invalid_size")
    return int(size)


def load_candidates(data, p):
    folder = data / "manifests"
    if (folder / "next").exists():
        folder = folder / "next"
    batch = read(folder / "candidates.json")
    sources = folder / "sources.json"
    if (batch["version"] != 1 or batch["source"] != "S01"
            or batch["policy_sha256"] != digest(json.dumps(p, sort_keys=True))
            or batch["manifest_sha256"] != file_hash(sources)):
        raise ValueError("Manifest or policy changed. Repeat offline selection.")
    hashes = {}
    for s in read(sources)["sources"]:
        year = s["year"]
        if year not in p["years"]:
            raise ValueError("Unexpected partition")
        key = f"metadata/parquet/year={year}/metadata.parquet"
        if s["url"] != BASE + key or file_hash(data / key) != s["sha256"]:
            raise ValueError("Source mismatch")
        hashes[year] = s["sha256"]
    rows = batch["candidates"]
    if len(rows) > p["max_candidates"]:
        raise ValueError("Candidate cap")
    seen = set()
    for c in rows:
        expected = candidate(c["original"], c["year"], hashes[c["year"]], p)
        if any(c[k] != value for k, value in expected.items()) or seen & identities(c):
            raise ValueError("Invalid candidate or duplicate")
        seen.update(identities(c))
    return rows


class Pilot:
    """One persisted charge per attempt, including partial and interrupted bodies."""
    def __init__(self, data, p, transport):
        self.raw = data / "raw"
        self.log = data / "logs/acquisition/events.jsonl"
        self.path = data / "manifests/acquisitions.json"
        self.p, self.transport = p, transport
        self.lock, self.blocked = RLock(), Event()
        if not self.path.exists() and (self.log.exists() or any(self.raw.iterdir())):
            raise ValueError("Missing ledger. Reconcile existing raw files and logs.")
        self.state = read(self.path) if self.path.exists() else dict(version=1, charged=0, records={})
        self.records = self.state["records"]
        self.reserved = 0

    def save(self, r, status, reason=None):
        r.update(status=status, reason=reason, updated_at=now())
        atomic(self.path, self.state)
        with self.log.open("a", encoding="utf8") as f:
            f.write(json.dumps({k: r[k] for k in ("document_id", "updated_at", "status", "reason", "attempts")}) + "\n")

    def prepare(self, rows, limit):
        work = []
        known = set()
        for doc, r in self.records.items():
            if location(r["year"], r["stem"])[0] != doc:
                raise ValueError("Corrupt acquisition ledger")
            known.update(r["identities"])
            final = self.raw / (doc + ".pdf")
            part = self.raw / (doc + ".part")
            if r["status"] in ("STAGED", "ACQUIRED"):
                target = final if final.exists() else part
                if not target.is_file() or file_hash(target) != r["sha256"]:
                    raise ValueError("Stored file mismatch. Reconcile manually.")
                if r["status"] == "STAGED":
                    if target == part:
                        os.replace(part, final)
                    self.save(r, "ACQUIRED")
            elif r["status"] in ("FETCHING", "RETRY"):
                part.unlink(missing_ok=True)
                # Retain any crash reservation. Its actual transfer is unknowable.
                if r["attempts"] >= self.p["retries"] + 1:
                    self.save(r, "FAILED", "interrupted_retry_limit")
        for c in rows:
            if len(work) >= limit:
                break
            doc = c["document_id"]
            r = self.records.get(doc)
            if r is None:
                if known & identities(c) or len(self.records) >= self.p["max_candidates"]:
                    continue
                r = dict(document_id=doc, year=c["year"], stem=c["original"]["path"],
                         source_url=c["source_url"], source_sha256=c["source_sha256"],
                         identities=sorted(identities(c)), attempts=0, status="CANDIDATE",
                         sha256=None, bytes=0, acquired_at=None, reason=None, updated_at=now())
                self.records[doc] = r
                known.update(r["identities"])
            if r["status"] in ("CANDIDATE", "FETCHING", "RETRY", "DEFERRED"):
                work.append(r)
        return work

    def reserve(self, r, amount):
        with self.lock:
            if self.blocked.is_set():
                raise Stop("batch_blocked", "DEFERRED")
            remaining = self.p["total_bytes"] - self.state["charged"]
            if amount is None:
                amount = min(self.p["file_bytes"], remaining)
            if amount <= 0 or amount > remaining:
                raise Stop("budget_or_inflight", "DEFERRED")
            self.space(amount)
            self.state["charged"] += amount
            self.reserved += amount
            r["reservation"] = amount
            self.save(r, "FETCHING")
            return amount

    def space(self, extra=0):
        try:
            check_space(self.raw, self.p, self.reserved + extra)
        except ValueError:
            raise Stop("disk_reserve", "DEFERRED")

    def transfer(self, r, part):
        url = r["source_url"]
        timeout = self.p["timeout_seconds"]
        with self.transport("HEAD", url, timeout) as response:
            estimate = headers(response, self.p, True)
        amount = self.reserve(r, estimate)
        received = 0
        h = hashlib.sha256()
        started = time.monotonic()
        try:
            with self.transport("GET", url, timeout) as response:
                length = headers(response, self.p)
                if length and length > amount:
                    raise Stop("changed_size")
                expected = length or estimate
                with part.open("xb") as f:
                    while True:
                        if self.blocked.is_set():
                            raise Stop("batch_blocked", "DEFERRED")
                        if time.monotonic() - started > timeout:
                            raise Stop("timeout", retry=True)
                        with self.lock:
                            self.space()
                        left = amount - received
                        if left == 0:
                            if length is None:
                                raise Stop("unverified_end_at_cap")
                            break
                        block = response.read(min(65536, left))
                        if not block:
                            break
                        received += len(block)
                        with self.lock:
                            self.space()
                            f.write(block)
                        h.update(block)
                        if length and received == length:
                            break
                    if expected is not None and received != expected:
                        raise Stop("truncated", retry=True)
                    f.flush()
                    os.fsync(f.fileno())
            with part.open("rb") as f:
                if f.read(5) != b"%PDF-":
                    raise Stop("signature", "QUARANTINED")
                f.seek(max(0, received - 1024))
                if b"%%EOF" not in f.read():
                    raise Stop("missing_eof", "QUARANTINED")
            return h.hexdigest(), received
        except Stop:
            raise
        except BaseException:
            # A failed socket read may have consumed bytes without returning them.
            received = amount
            raise
        finally:
            with self.lock:
                self.reserved -= amount
                self.state["charged"] -= amount - received
                r["reservation"] = 0

    def worker(self, r):
        doc = r["document_id"]
        part, final = self.raw / (doc + ".part"), self.raw / (doc + ".pdf")
        while True:
            with self.lock:
                if self.blocked.is_set():
                    self.save(r, "DEFERRED", "batch_blocked")
                    return
                if self.state["charged"] >= self.p["total_bytes"]:
                    self.save(r, "DEFERRED", "budget_or_inflight")
                    return
                if sum(item["attempts"] for item in self.records.values()) >= self.p["max_candidates"]:
                    self.save(r, "DEFERRED", "attempt_limit")
                    return
                if final.exists() or part.exists():
                    self.save(r, "QUARANTINED", "path_conflict")
                    return
                r["attempts"] += 1
                self.save(r, "FETCHING")
            try:
                checksum, size = self.transfer(r, part)
            except Stop as exc:
                failure = exc
            except (ssl.SSLError, PermissionError) as exc:
                failure = Stop(type(exc).__name__)
            except (OSError, http.client.HTTPException) as exc:
                failure = Stop(type(exc).__name__, retry=isinstance(exc, (TimeoutError, ConnectionError,
                                                                         http.client.IncompleteRead)))
            else:
                with self.lock:
                    r.update(sha256=checksum, bytes=size, acquired_at=now())
                    for other in self.records.values():
                        if other["status"] == "ACQUIRED" and other["sha256"] == checksum:
                            part.unlink()
                            r["duplicate_of"] = other["document_id"]
                            self.save(r, "DUPLICATE", "same_pdf")
                            return
                    self.save(r, "STAGED")
                    os.replace(part, final)
                    self.save(r, "ACQUIRED")
                return
            part.unlink(missing_ok=True)
            with self.lock:
                if failure.status == "BLOCKED":
                    self.blocked.set()
                # Once HEAD has been attempted, even a deferral consumes a slot.
                retry = failure.retry and r["attempts"] <= self.p["retries"]
                self.save(r, "RETRY" if retry else failure.status, str(failure))
            if not retry:
                return
            time.sleep(min(2 ** r["attempts"], 30))


def run(data, p, execute=False, limit=None, transport=request):
    if limit is None:
        limit = min(p["accepted_target"], p["max_candidates"])
    if limit < 1 or limit > p["max_candidates"]:
        raise ValueError("Invalid batch limit")
    if not execute:
        rows = load_candidates(data, p)
        pilot = Pilot(data, p, transport)
        remaining = p["total_bytes"] - pilot.state["charged"]
        pending = sum(c["document_id"] not in pilot.records or
                      pilot.records[c["document_id"]]["status"] in ("CANDIDATE", "DEFERRED", "FETCHING", "RETRY")
                      for c in rows)
        check_space(data / "raw", p)
        attempts = sum(r["attempts"] for r in pilot.records.values())
        available = max(0, p["max_candidates"] - attempts)
        return {"dry_run_candidates": min(limit, pending, available) if remaining > 0 else 0,
                "remaining_bytes": remaining, "attempts_left": available}
    check_space(data / "raw", p)
    with exclusive(data / "manifests/pilot"):
        rows = load_candidates(data, p)
        pilot = Pilot(data, p, transport)
        work = pilot.prepare(rows, limit)
        with ThreadPoolExecutor(max_workers=p["workers"]) as pool:
            list(pool.map(pilot.worker, work))
        return {"charged": pilot.state["charged"],
                "records": {k: r["status"] for k, r in pilot.records.items()}}


if __name__ == "__main__":
    parser = args(__doc__)
    parser.add_argument("--limit", type=int, help="Maximum candidates attempted in this invocation")
    options = parser.parse_args()
    print(json.dumps(run(DATA, policy(options.config), options.execute, options.limit)))
