"""Bounded, resumable open-data import. No Indian Kanoon calls."""
import argparse
from collections import Counter
from datetime import date
from pathlib import Path
import os
import re
import shutil
import time

import httpx

from app.services.open_courts import records, read_pdf, fetch, high_courts
from app.services.acquisition import exclusive, Pause

RESERVE = 4 * 1024**3


def citation_key(value):
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def stage(row, text):
    # Run expensive model inference in memory without taking the application's writer lock.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session, make_transient
    from app.models.legal_document import LegalDocument as Doc
    from app.models.multilingual_index import MultilingualIndex as Chunk
    from app.services.acquisition_repository import Repository
    engine = create_engine("sqlite://")
    try:
        Doc.__table__.create(engine)
        Chunk.__table__.create(engine)
        with Session(engine) as scratch:
            _, doc = Repository.store(scratch, None, None, row["title"], row["court"], row["date"],
                                      "judgment", False, text, row["citation"], public=row)
            chunks = scratch.query(Chunk).filter_by(document_id=doc.id).all()
            for item in [doc, *chunks]:
                make_transient(item)
                item.id = None
            return doc, chunks
    finally:
        engine.dispose()


def publish(db, row, text):
    from app.models.legal_document import LegalDocument as Doc
    from app.repositories.document_repository import content_hash, lock_provider_write, official_documents
    from app.services.legal_document_processor import legal_document_processor as processor
    from app.services.multilingual_indexing_service import multilingual_indexing_service as index

    digest = content_hash(processor.clean_judgment_text(text))
    if not digest:
        raise ValueError("Empty judgment")
    cite = citation_key(row["citation"])
    existing = official_documents(db)

    def duplicate():
        if existing.filter(Doc.source_file == row["key"]).first():
            return "existing"
        for old in existing.with_entities(Doc.citation, Doc.judgment_text, Doc.extracted_text).yield_per(32):
            if cite and len(cite) >= 8 and citation_key(old.citation) == cite:
                return "same_citation"
            if content_hash(old.judgment_text or old.extracted_text) == digest:
                return "same_text"
        return None

    skip = duplicate()
    if skip:
        return skip
    doc, chunks = stage(row, text)
    lock_provider_write(db, row["key"])
    skip = duplicate()
    if skip:
        return skip
    db.add(doc)
    db.flush()
    for chunk in chunks:
        chunk.document_id = doc.id
    db.add_all(chunks)
    db.flush()
    if not existing.filter(Doc.id == doc.id).first() or not index.is_indexed(db, doc.id):
        raise ValueError("Source or index validation failed")
    return "inserted"


def run(client, sessions, path, court, year, code, limit, max_chars=None):
    from app.models.legal_document import LegalDocument as Doc
    from app.repositories.document_repository import official_documents
    stats = Counter()
    with sessions() as db:
        known = {k for k, in official_documents(db).with_entities(Doc.source_file)}
    for row in records(client, court, year, code):
        if row["key"] in known:
            stats["existing"] += 1
            continue
        if shutil.disk_usage(path.parent).free < RESERVE:
            raise RuntimeError("Stopping to preserve 4 GiB of free storage")
        try:
            text = read_pdf(fetch(client, row["url"]))
            if max_chars and len(text) > max_chars:
                stats["deferred"] += 1
                if stats["deferred"] >= 12:
                    break
                continue
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in (403, 404):
                raise
            print("Unavailable", row["url"], exc.response.status_code, flush=True)
            stats["unavailable"] += 1
        except (ValueError, RuntimeError) as exc:
            stats["review"] += 1
            print("Review", row["url"], type(exc).__name__, flush=True)
        else:
            with sessions() as db, db.begin():
                outcome = publish(db, row, text)
            known.add(row["key"])
            stats[outcome] += 1
            print(court, year, outcome, row["key"], dict(stats), flush=True)
        if stats["inserted"] >= limit or stats["unavailable"] + stats["review"] >= 25:
            break
    print("Summary", court, year, dict(stats), flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--court", choices=["supreme", "high", "both"], default="both")
    parser.add_argument("--year", type=int)
    parser.add_argument("--through", type=int)
    parser.add_argument("--code", help="High Court code, e.g. 33_10 for Madras")
    parser.add_argument("--unrepresented-only", action="store_true", help="Skip High Court codes already present for this year")
    parser.add_argument("--each-high-court", action="store_true", help="Apply limit separately by court")
    parser.add_argument("--max-chars", type=int, help="Defer longer documents without truncation")
    parser.add_argument("--limit", type=int, default=5, help="New documents per court dataset per year")
    parser.add_argument("--rotate", action="store_true", help="One Supreme Court year and one High Court partition per pass")
    parser.add_argument("--repeat-hours", type=int, help="Repeat discovery for the selected years at this interval")
    args = parser.parse_args()
    if args.repeat_hours is not None and args.repeat_hours < 1:
        parser.error("Repeat interval must be positive")
    if args.rotate and (args.year or args.through or args.code or args.each_high_court or args.court != "both"):
        parser.error("Rotation selects its own years and courts")
    if args.unrepresented_only and not args.each_high_court:
        parser.error("Use --unrepresented-only with --each-high-court")
    if args.each_high_court and args.code:
        parser.error("Select all High Courts or one code")
    if args.max_chars is not None and args.max_chars < 300:
        parser.error("Use a minimum of 300 characters")
    if args.limit <= 0 or (args.through and not args.year):
        parser.error("Use a positive limit and a starting year for a range")
    if args.year and not 1800 <= args.year <= (args.through or args.year) <= date.today().year:
        parser.error("Invalid years")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    from app.core.database import SessionLocal, engine
    path = Path(engine.url.database or "").resolve()
    if engine.dialect.name != "sqlite" or not path.is_file():
        parser.error("Run from backend_fastapi with the existing SQLite repository")
    if shutil.disk_usage(path.parent).free < RESERVE:
        parser.error("Less than 4 GiB free")
    while True:
        try:
            complete = sync_once(args, path, SessionLocal)
        except (Pause, httpx.TransportError) as exc:
            if not args.repeat_hours:
                raise
            complete = False
            print("Retry at next interval", type(exc).__name__, flush=True)
        if not args.repeat_hours:
            return 0 if complete else 2
        time.sleep(args.repeat_hours * 3600)


def sync_once(args, path, sessions):
    complete = True
    with exclusive(str(path)+".acquisition.db"), httpx.Client(timeout=90, trust_env=False) as client:
        if args.rotate:
            return rotate(args, client, sessions, path)
        for court in (["supreme", "high"] if args.court == "both" else [args.court]):
            start = args.year or (1950 if court == "supreme" else 2024)
            for year in range(start, (args.through or start)+1):
                codes = high_courts(client, year) if court == "high" and args.each_high_court else [
                    args.code if court == "high" else None]
                if court == "high" and args.unrepresented_only:
                    from app.models.legal_document import LegalDocument as Doc
                    from app.repositories.document_repository import official_documents
                    with sessions() as db:
                        urls = official_documents(db).with_entities(Doc.document_url).filter(
                            Doc.source == "dattam_high", Doc.year == year, Doc.indexing_status == "completed")
                        present = {m[1] for url, in urls if (m := re.search(r"/court=([0-9]+_[0-9]+)/", url))}
                        codes = [code for code in codes if code not in present]
                print("Plan", court, year, len(codes), "partitions", flush=True)
                for code in codes:
                    print("Starting", court, year, code, flush=True)
                    try:
                        totals = run(client, sessions, path, court, year, code, args.limit, args.max_chars)
                        if totals["unavailable"] or totals["review"] or totals["deferred"]:
                            complete = False
                    except httpx.TransportError as exc:
                        complete = False
                        print("Incomplete", court, year, code, type(exc).__name__, flush=True)
                        if len(codes) == 1:
                            raise


    return complete


def rotate(args, client, sessions, path):
    """Advance once per completed batch. A killed worker resumes from the last saved position."""
    import json
    from app.services.open_courts import available_years

    cursor = path.with_name(path.name + ".public-cursor.json")
    progress = json.loads(cursor.read_text()) if cursor.exists() else {}
    def save():
        tmp = cursor.with_suffix(".tmp")
        tmp.write_text(json.dumps(progress))
        tmp.replace(cursor)

    if shutil.disk_usage(path.parent).free < RESERVE:
        raise RuntimeError("Stopping to preserve 4 GiB of free storage")
    complete = True
    for court in ("supreme", "high"):
        years = sorted(available_years(client, court), reverse=True)
        if not years:
            raise ValueError("No public year partitions")
        previous = progress.get(court)
        # Move to the next earlier available year, including after a year was removed.
        year = next((y for y in years if previous is None or y < previous), years[0])
        code = None
        if court == "high":
            codes = high_courts(client, year)
            if codes:
                key = "court_" + str(year)
                code = codes[progress.get(key, 0) % len(codes)]
                progress[key] = progress.get(key, 0) + 1
        print("Rotating", court, year, code, flush=True)
        if court == "supreme" or code:
            counts = run(client, sessions, path, court, year, code, args.limit, args.max_chars)
            if counts["review"] or counts["unavailable"] or counts["deferred"]:
                complete = False
        progress[court] = year
        save()
    return complete


if __name__ == "__main__":
    raise SystemExit(main())
