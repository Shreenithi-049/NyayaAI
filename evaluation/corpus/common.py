"""Offline-safe helpers shared by the independent pilot CLIs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend_fastapi"))
from app.services.acquisition import exclusive
from app.services.open_courts import root

BASE = root("supreme")
DATA = HERE / "data"
FOLDERS = ("metadata", "raw", "processed", "manifests", "quarantine",
           "statutes", "logs/acquisition", "logs/processing")
MARGIN = 4 * 1024**2  # room for status updates and filesystem allocation


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def paragraph_id(document_id, text, occurrence=1):
    """Number repeated identical paragraphs within a single representation."""
    if occurrence < 1 or not text.strip():
        raise ValueError("Paragraph content and positive occurrence required")
    return f"{document_id}:p:{digest(' '.join(text.split()))}:{occurrence}"


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text("utf8"))


def atomic(path, record):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(json.dumps(record, ensure_ascii=False, allow_nan=False).encode())
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def layout(data):
    for folder in FOLDERS:
        (data / folder).mkdir(exist_ok=True, parents=True)


def policy(path=HERE / "policy.json"):
    p = read(path)
    if (p["source"], p["language"]) != ("S01", "english"):
        raise ValueError("Only public S01 English is supported")
    for key in ("accepted_target", "max_candidates", "total_bytes", "file_bytes",
                "reserve_bytes", "workers", "timeout_seconds", "retries", "seed",
                "explore_percent"):
        if type(p[key]) is not int or p[key] < (0 if key in ("retries", "seed", "explore_percent") else 1):
            raise ValueError(key)
    if (p["reserve_bytes"] < 8 * 1024**3 or p["explore_percent"] > 100
            or p["max_candidates"] > 200 or p["workers"] > 2
            or p["file_bytes"] > 20 * 1024**2 or p["total_bytes"] > 250 * 1024**2):
        raise ValueError("Unsafe reserve or exploration percentage")
    if not p["years"] or any(type(y) is not int or not 1950 <= y <= 9999 for y in p["years"]):
        raise ValueError("Invalid years")
    if not p["domains"] or any(type(d["target"]) is not int or d["target"] <= 0 or
                               not d["terms"] or any(not isinstance(t, str) or not t.strip()
                                                     for t in d["terms"])
                               for d in p["domains"].values()):
        raise ValueError("Invalid domain configuration")
    return p


def args(description):
    parser = argparse.ArgumentParser(description=description, allow_abbrev=False)
    parser.add_argument("--config", type=Path, default=HERE / "policy.json")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Default, no writes or HTTP")
    mode.add_argument("--execute", action="store_true", help="Explicitly enable side effects")
    return parser


def location(year, stem):
    if not isinstance(stem, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,149}", stem):
        raise ValueError("Unsafe source stem")
    original = f"year={year}/{stem}"
    return ("sc-" + digest("S01/" + original), original,
            BASE + f"data/pdf/year={year}/english/{stem}_EN.pdf")


def check_space(folder, p, extra=0):
    if shutil.disk_usage(folder).free < p["reserve_bytes"] + MARGIN + extra:
        raise ValueError("disk_reserve")
