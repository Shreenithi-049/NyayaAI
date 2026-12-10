"""
Backfill multilingual embeddings for all existing legal_documents.

Writes to the multilingual_index table AND syncs legal_documents.multilingual_embedding.

Usage (from backend_fastapi/):
    python scripts/backfill_multilingual_embeddings.py [--force] [--batch 20]

Options:
    --force     Re-index documents even if they already have embeddings.
    --batch N   Commit every N documents (default: 20).
    --retry     Only process documents that have no index rows yet.

Each document is processed in its own session so a single failure never
poisons the batch.  Safe to interrupt and resume.
"""

import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.legal_document import LegalDocument
from app.models.multilingual_index import MultilingualIndex
from app.services.multilingual_indexing_service import multilingual_indexing_service


def parse_args():
    p = argparse.ArgumentParser(description="Backfill multilingual embeddings")
    p.add_argument("--force", action="store_true", help="Re-index all documents")
    p.add_argument("--batch", type=int, default=20, help="Commit every N docs")
    p.add_argument("--retry", action="store_true", help="Only retry unindexed docs")
    return p.parse_args()


def _get_doc_ids_to_process(force: bool, retry: bool) -> list[int]:
    """Return the list of document IDs that need indexing."""
    db = SessionLocal()
    try:
        docs = db.query(LegalDocument).order_by(LegalDocument.id).all()
        if force:
            return [doc.id for doc in docs]
        return [
            doc.id
            for doc in docs
            if multilingual_indexing_service.needs_indexing(db, doc)
        ]
    finally:
        db.close()


def _process_one(doc_id: int, force: bool) -> dict:
    """
    Open a fresh session, index one document, commit only on full success, close.
    Returns the result dict from index_document.
    """
    db = SessionLocal()
    try:
        doc = db.get(LegalDocument, doc_id)
        if not doc:
            return {"document_id": doc_id, "chunks_indexed": 0,
                    "chunks_skipped": 0, "chunks_failed": 1, "language": "unknown"}
        result = multilingual_indexing_service.index_document(db, doc, force=force)
        if result["chunks_failed"] == 0:
            db.commit()
        else:
            db.rollback()
        return result
    except Exception as exc:
        try:
            db.rollback()
        except Exception:
            pass
        raise exc
    finally:
        db.close()


def main():
    args = parse_args()

    doc_ids = _get_doc_ids_to_process(args.force, args.retry)

    # Count totals for the header
    db = SessionLocal()
    total_in_db = db.query(LegalDocument).count()
    db.close()

    mode = "force" if args.force else ("retry" if args.retry else "incremental")
    print("Mode                  : %s" % mode)
    print("Total documents in DB : %d" % total_in_db)
    print("Documents to process  : %d" % len(doc_ids))
    print("Batch size            : %d" % args.batch)
    print("-" * 60)

    if not doc_ids:
        print("Nothing to do.")
        return

    processed     = 0
    total_indexed = 0
    total_skipped = 0
    total_failed  = 0
    errors        = []

    for i, doc_id in enumerate(doc_ids, 1):
        try:
            result = _process_one(doc_id, args.force)
            total_indexed += result["chunks_indexed"]
            total_skipped += result["chunks_skipped"]
            total_failed  += result["chunks_failed"]
            processed += 1

            status = "OK" if result["chunks_failed"] == 0 else "PARTIAL"
            print(
                "[%s] id=%-4d  lang=%-3s  chunks=%d  skipped=%d  failed=%d"
                % (
                    status,
                    doc_id,
                    result["language"],
                    result["chunks_indexed"],
                    result["chunks_skipped"],
                    result["chunks_failed"],
                )
            )

        except Exception as exc:
            errors.append((doc_id, str(exc)[:120]))
            print("[ERR]  id=%-4d  -- %s" % (doc_id, str(exc)[:100]))

        if i % args.batch == 0:
            print("  --- checkpoint: %d/%d ---" % (i, len(doc_ids)))

    print()
    print("=" * 60)
    print("Backfill complete")
    print("  Documents processed : %d" % processed)
    print("  Chunks indexed      : %d" % total_indexed)
    print("  Chunks skipped      : %d" % total_skipped)
    print("  Chunks failed       : %d" % total_failed)
    print("  Document errors     : %d" % len(errors))
    if errors:
        print("  Failed IDs          : %s" % [e[0] for e in errors])
    print("=" * 60)


if __name__ == "__main__":
    main()
