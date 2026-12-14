"""Read-only identity and text overlap report for the configured SQLite repository."""
from collections import defaultdict
import json
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.legal_document import LegalDocument
from app.repositories.document_repository import content_hash, official_documents, provider_id, raw_official_source


def report(db):
    canonical = {doc.id for doc in official_documents(db).filter(raw_official_source()).with_entities(LegalDocument.id)}
    groups, hashes = defaultdict(list), defaultdict(list)
    invalid = []
    for doc in db.query(LegalDocument).filter(raw_official_source()).yield_per(32):
        tid = provider_id(doc)
        if not tid:
            invalid.append(doc.id)
            continue
        groups[tid].append(doc.id)
        if doc.id in canonical:
            digest = content_hash(doc.judgment_text or doc.extracted_text)
            if digest:
                hashes[digest].append(tid)
    return {
        "official_rows": sum(map(len, groups.values())) + len(invalid),
        "provider_ids": len(groups), "canonical_rows": len(canonical),
        "invalid_ids": invalid,
        "aliases": [{"provider_id": tid, "canonical": next((i for i in ids if i in canonical), None),
                     "other_rows": sorted(set(ids) - canonical)}
                    for tid, ids in groups.items() if len(ids) > 1],
        "matching_text_distinct_ids": [sorted(ids) for ids in hashes.values() if len(ids) > 1],
    }


if __name__ == "__main__":
    url = make_url(get_settings().DATABASE_URL)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise SystemExit("Expected a file-backed SQLite repository")
    path = Path(url.database).resolve()
    if not path.is_file():
        raise SystemExit("Run from backend_fastapi")
    engine = create_engine("sqlite:///" + path.as_uri() + "?mode=ro&uri=true")
    with Session(engine) as session:
        print(json.dumps(report(session), indent=2))
