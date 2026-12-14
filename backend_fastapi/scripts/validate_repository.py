"""Offline repository validation. Run python -m scripts.validate_repository from backend_fastapi."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch


def timed(operation):
    start = perf_counter()
    result = operation()
    return result, round(perf_counter() - start, 3)


def main():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    from sqlalchemy import create_engine, insert
    from sqlalchemy.orm import Session
    import torch
    from app.core.database import Base, engine
    from app.models.legal_document import LegalDocument as Doc, DocumentCategory
    from app.models.multilingual_index import MultilingualIndex as Chunk
    from app.repositories.document_repository import official_documents, searchable_source
    from app.services.multilingual_indexing_service import multilingual_indexing_service as index
    from app.services.multilingual_embedding_service import multilingual_embedding_service as model
    from app.services.multilingual_search_service import multilingual_search_service as search
    from app.services.repository_stats import repository_stats

    if engine.dialect.name != "sqlite" or not engine.url.database:
        raise RuntimeError("Requires the local SQLite repository")
    uri = Path(engine.url.database).resolve().as_uri() + "?mode=ro"
    readonly = create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
    report = dict(logical_cpu=os.cpu_count(), torch_threads=torch.get_num_threads(),
                  cuda=torch.cuda.is_available())
    with Session(readonly) as db:
        stats, report["stats_seconds"] = timed(lambda: repository_stats(db))
        report["counts"] = {k: stats[k] for k in ("acquired", "indexed", "pending", "failed", "chunks", "aliases")}
        report["ids_1_to_86"] = db.query(Doc).filter(Doc.id.between(1, 86)).count()
        report["quick_check"] = db.connection().exec_driver_sql("PRAGMA quick_check").scalar()
        report["foreign_key_errors"] = len(db.connection().exec_driver_sql("PRAGMA foreign_key_check").all())
        def audit():
            return sum(index.is_indexed(db, row.id) for row in official_documents(db).yield_per(16))
        report["valid"], report["audit_seconds"] = timed(audit)
        report["eligible"] = db.query(Doc.id).filter(searchable_source()).count()
        print(json.dumps(report), flush=True)
        assert report["quick_check"] == "ok" and not report["foreign_key_errors"]
        assert report["valid"] == report["eligible"] == stats["indexed"] == stats["acquired"]
        assert all(sum(group["count"] for group in stats[key]) == stats["acquired"]
                   for key in ("years", "categories", "courts"))
        query = "Section 19"
        vector, cold = timed(lambda: model.embed(query))
        loaded = model._model
        _, warm = timed(lambda: model.embed(query))
        assert loaded is model._model and len(vector) == 1024
        print(json.dumps(dict(first_embed_s=cold, warm_embed_s=warm, device=str(loaded.device))), flush=True)
        for text in (query, "பிரிவு 19", "धारा 19"):
            result, seconds = timed(lambda: search.search(db, text, top_k=5, official_only=True))
            hits = result["results"]
            assert hits and len({r["document_id"] for r in hits}) == len(hits)
            assert all(r["source_url"] for r in hits)
            print(json.dumps(dict(language=result["query_language"], hits=len(hits), seconds=seconds)), flush=True)
    readonly.dispose()

    # Measure the real SQL, vector parsing and ranking paths with cached query inference.
    body = "Section 19. Example for offline performance measurement."
    raw = json.dumps(vector)
    with TemporaryDirectory() as tmp, patch.object(model, "embed", return_value=vector):
        test = create_engine("sqlite:///" + str(Path(tmp) / "scale.db"))
        try:
            Base.metadata.create_all(test)
            with Session(test) as db:
                for offset in range(0, 1500, 150):
                    ids = range(offset+1, offset+151)
                    db.execute(insert(Doc), [dict(id=i, source="indian_kanoon", external_id=str(i),
                        title=f"Section 19 in Example {i}", category=DocumentCategory.ACT,
                        source_file=f"example-{i}", judgment_text=body, multilingual_embedding=raw,
                        indexing_status="completed") for i in ids])
                    db.execute(insert(Chunk), [dict(document_id=i, chunk_index=0, chunk_text=body,
                        document_language="en", embedding_vector=raw, embedding_dim=1024,
                        content_hash=hashlib.sha256(body.encode()).hexdigest(), model_name=model.model_name)
                        for i in ids])
                    db.commit()
                    if offset in (0, 1350):
                        stats, elapsed = timed(lambda: repository_stats(db))
                        hits, latency = timed(lambda: search.search(db, query, top_k=5, official_only=True))
                        assert stats["indexed"] == offset + 150 and hits["total_results"] == 5
                        print(json.dumps(dict(synthetic=stats["indexed"], stats_s=elapsed,
                                              search_s=latency)), flush=True)
        finally:
            test.dispose()


if __name__ == "__main__":
    main()
