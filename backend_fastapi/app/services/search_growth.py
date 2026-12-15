"""Best-effort, insert-only enrichment from authenticated search results."""
import logging
import os
import shutil
from threading import Lock

from app.core.database import SessionLocal
from app.repositories import document_repository as repo
from app.services import indian_kanoon_service as ik
from app.services.ik_ingestion_service import save_metadata
from app.services.ik_transport import allowance, free_account

log = logging.getLogger(__name__)
_writer = Lock()


def bound(name, default, maximum):
    try:
        return max(0, min(maximum, int(os.getenv(name, str(default)))))
    except ValueError:
        return 0


def enabled():
    return (os.getenv("IK_ALLOW_DOCUMENT_RETENTION") == "1"
            and os.getenv("IK_AUTO_IMPORT", "1") == "1" and (free_account() or allowance() > 0))


def schedule(tasks, results):
    if tasks is None or not enabled():
        return
    ids = []
    for row in results:
        if row.get("origin") != "live":
            continue
        tid = repo.normalize_tid(row.get("doc_id") or row.get("id"))
        if tid and tid not in ids:
            ids.append(tid)
    if ids and bound("IK_IMPORT_LIMIT", 3, 10):
        tasks.add_task(import_ranked, ids[:10])


def import_ranked(ids):
    # One result page maximum. No parallel encoders or duplicate HTTP requests.
    remaining = bound("IK_IMPORT_LIMIT", 3, 10)
    for tid in dict.fromkeys(ids[:10]):
        if not remaining or not enabled():
            break
        with _writer:
            outcome = import_first_new([tid])
            if outcome is False:
                return False
            if outcome is True:
                remaining -= 1
    return True


def import_first_new(ids):
    try:
        if not enabled() or shutil.disk_usage(os.getcwd()).free < 4 * 1024**3:
            return False
        with SessionLocal() as db:
            for tid in ids:
                if repo.get_by_external_id(db, tid) is not None:
                    continue
                db.rollback()  # release the read transaction before waiting on HTTP
                body = ik.fetch_document_metadata(tid, report_failure=True)
                if not body or not (body.get("judgment_text") or "").strip():
                    return True  # even an empty provider response consumes a request
                if not enabled() or shutil.disk_usage(os.getcwd()).free < 4 * 1024**3:
                    return False
                repo.lock_provider_write(db, tid)
                if repo.get_by_external_id(db, tid) is None:
                    save_metadata(db, tid, body, pdf=False)
                    log.info("Indexed new Indian Kanoon search result")
                return True
            return None
    except Exception as exc:
        log.warning("Search enrichment skipped (%s)",type(exc).__name__)
        return False
