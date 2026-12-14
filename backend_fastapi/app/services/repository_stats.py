"""Read-only counts for the canonical provider corpus and its worker checkpoint."""
from collections import Counter
from contextlib import closing
from datetime import timezone
from pathlib import Path
import sqlite3

from sqlalchemy import case, func, select
from app.models.legal_document import LegalDocument as Doc
from app.models.multilingual_index import MultilingualIndex as Chunk
from app.repositories.document_repository import official_source, valid_source
from app.services.multilingual_embedding_service import multilingual_embedding_service as model


def worker_stats(bind):
    data = dict(duplicatesSkipped=None, lastSuccessfulSync=None, syncState="never",
                lastSyncAttempt=None, checkpoint="absent")
    if bind.dialect.name != "sqlite" or not bind.url.database:
        data.update(checkpoint="unavailable", syncState="unknown")
        return data
    path = Path(bind.url.database + ".acquisition.db").resolve()
    if not path.is_file():
        return data
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            db.execute("BEGIN")
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            data["checkpoint"] = "available"
            if "items" in tables:
                skipped = db.execute("SELECT count(*) FROM items WHERE state='existing'").fetchone()[0]
                if "duplicate_counts" in tables:
                    skipped += db.execute("SELECT coalesce(sum(skipped),0) FROM duplicate_counts").fetchone()[0]
                data["duplicatesSkipped"] = skipped
            if "daily_runs" in tables:
                latest = db.execute("SELECT state,started FROM daily_runs ORDER BY day DESC LIMIT 1").fetchone()
                if latest:
                    data["syncState"], started = latest
                    data["lastSyncAttempt"] = started.replace(" ", "T") + "Z"
                    success = db.execute("SELECT max(success) FROM daily_runs WHERE state='finished'").fetchone()[0]
                    if success:
                        data["lastSuccessfulSync"] = success.replace(" ", "T") + "Z"
    except (sqlite3.Error, AttributeError):
        data.update(checkpoint="unavailable", syncState="unknown", duplicatesSkipped=None)
    return data


def repository_stats(db):
    # Aggregate metadata only. Never load judgment text or embedding vectors into Python.
    chunks = select(Chunk.document_id.label("doc"), func.count().label("n"),
                    func.min(Chunk.chunk_index).label("first"), func.max(Chunk.chunk_index).label("last")
                    ).where(Chunk.model_name == model.model_name, Chunk.embedding_dim == model.expected_dim,
                            Chunk.embedding_vector.isnot(None)).group_by(Chunk.document_id).subquery()
    ready = (Doc.indexing_status == "completed") & Doc.multilingual_embedding.isnot(None) & (
        chunks.c.first == 0) & (chunks.c.last + 1 == chunks.c.n)
    corpus = select(Doc.id, Doc.source, Doc.court, Doc.year, Doc.category, Doc.loaded_at,
                    case((ready, "indexed"), (Doc.indexing_status == "failed", "failed"),
                         else_="pending").label("state"),
                    func.coalesce(chunks.c.n, 0).label("chunks")).outerjoin(
                        chunks, chunks.c.doc == Doc.id).where(official_source()).cte()
    c = corpus.c
    # Compute all breakdowns from one snapshot even if the worker publishes mid-request.
    raw_count = select(func.count(Doc.id)).where(valid_source()).correlate(None).scalar_subquery()
    rows = db.execute(select(
        c.source, c.court, c.year, c.category, c.state, func.count(c.id), func.sum(c.chunks),
        func.max(c.loaded_at), raw_count
    ).group_by(c.source, c.court, c.year, c.category, c.state))
    courts, years, categories, states = Counter(), Counter(), Counter(), Counter()
    sources = Counter()
    count = raw_total = 0
    loaded = None
    for source, court, year, category, state, size, n_chunks, latest, raw_total in rows:
        sources[source if source in ("dattam_high", "dattam_supreme") else "indian_kanoon"] += size
        courts[(court or "").strip() or None] += size
        years[year] += size
        categories[getattr(category, "value", category)] += size
        states[state] += size
        count += n_chunks
        if latest and (loaded is None or latest > loaded):
            loaded = latest

    def groups(counts):
        return [{"value": key, "count": n} for key, n in counts.most_common()]

    total = sum(states.values())
    if loaded and loaded.tzinfo is None:
        loaded = loaded.replace(tzinfo=timezone.utc)
    return dict(acquired=total, indexed=states["indexed"], failed=states["failed"], pending=states["pending"],
                chunks=count, aliases=raw_total-total,
                latestAcquisition=loaded.isoformat() if loaded else None,
                sources=groups(sources), courts=groups(courts), years=groups(years), categories=groups(categories),
                **worker_stats(db.get_bind()))
