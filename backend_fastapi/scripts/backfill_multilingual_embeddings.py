"""Offline, resumable BGE-M3 maintenance for canonical Indian Kanoon records."""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

from app.core.database import SessionLocal
from app.models.legal_document import LegalDocument
from app.repositories.document_repository import official_documents, provider_id, lock_provider_write
from app.services.multilingual_indexing_service import _best_text, multilingual_indexing_service as index


def process(doc_id, force=False, audit=False):
    with SessionLocal() as db:
        query = official_documents(db).filter(LegalDocument.id == doc_id)
        doc = query.first()
        if not doc or not _best_text(doc):
            return "skipped"
        if not force and not index.needs_indexing(db, doc):
            if doc.indexing_status == "completed":
                return "ready"
            if audit:
                return "status_only"
        elif audit:
            return "needs_index"
        tid = (provider_id(doc) or doc.source_file)
        lock_provider_write(db, tid)
        doc = query.populate_existing().first()
        if not doc or (provider_id(doc) or doc.source_file) != tid:
            return "skipped"
        if not force and not index.needs_indexing(db, doc):
            doc.indexing_status = "completed"
            db.commit()
            return "status_only"
        result = index.index_document(db, doc, force=force)
        db.flush()
        if result["chunks_failed"] or not index.is_indexed(db, doc_id):
            db.rollback()
            raise RuntimeError("Incomplete index")
        db.commit()
        return "indexed"


def backfill(batch=20, force=False, audit=False):
    from collections import Counter
    counts = Counter()
    cursor = 0
    while True:
        with SessionLocal() as db:
            ids = official_documents(db).with_entities(LegalDocument.id).filter(
                LegalDocument.id > cursor).order_by(LegalDocument.id).limit(batch).all()
        if not ids:
            return dict(counts)
        for cursor, in ids:
            try:
                state = process(cursor, force, audit)
            except Exception as exc:
                state = "failed"
                print("Index failure", cursor, type(exc).__name__, flush=True)
                if not audit:
                    with SessionLocal() as db:
                        doc = official_documents(db).filter(LegalDocument.id == cursor).first()
                        if doc:
                            lock_provider_write(db, (provider_id(doc) or doc.source_file))
                            db.refresh(doc)
                            if index.needs_indexing(db, doc):
                                doc.indexing_status = "failed"
                                db.commit()
            counts[state] += 1
        print("Through ID", cursor, dict(counts), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, default=20, help="Document IDs per page")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--force", action="store_true")
    mode.add_argument("--retry", action="store_true", help="Resume incomplete or stale records")
    mode.add_argument("--audit", action="store_true", help="Read-only completeness check")
    args = parser.parse_args()
    if args.batch < 1:
        parser.error("Use a positive batch size")
    counts = backfill(args.batch, args.force, args.audit)
    print("Backfill summary", counts)
    return int(bool(counts.get("failed")))


if __name__ == "__main__":
    raise SystemExit(main())
