from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.legal_document import DocumentCategory, LegalDocument
from app.models.multilingual_index import MultilingualIndex
from app.repositories import document_repository as repo
from app.services.acquisition import Pause, Unavailable
from app.services.acquisition_repository import Repository
from scripts.audit_provider_ids import report


def fixture(name, tid, text=None, legacy=False):
    return LegalDocument(source_file=name, title=name, category=DocumentCategory.ACT,
                         judgment_text=text, external_id=None if legacy else tid,
                         source=f"https://www.indiankanoon.org/doc/{tid}/" if legacy else "indian_kanoon")


class IdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        engine = create_engine("sqlite:///" + str(Path(tmp.name) / "test.db"))
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine, autoflush=False)
        self.sink = Repository(self.sessions)

    def test_aliases_and_equal_text_distinct_ids(self):
        with self.sessions() as db:
            db.add_all([fixture("snippet", "123", legacy=True), fixture("full", "123", "Body"),
                        fixture("another", "456", "Body "), fixture("mock", "invalid")])
            db.commit()
            self.assertEqual(repo.count(db), 2)
            self.assertEqual(repo.get_by_external_id(db, "00123").id, 2)
            self.assertEqual(repo.get_official_by_id(db, 1).title, "snippet")
            self.assertIsNone(repo.get_official_by_id(db, 4))
            self.assertEqual(report(db)["matching_text_distinct_ids"], [["123","456"]])
            self.assertEqual(db.query(LegalDocument).count(), 4)

    def test_concurrent_writers(self):
        def write(i):
            with self.sessions() as db:
                return repo.create_document(db, fixture(str(i), "888", legacy=bool(i % 2))).id
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(set(pool.map(write, range(10))), {1})
        with self.sessions() as db:
            self.assertEqual(db.query(LegalDocument).count(), 1)

    def test_full_update_rollback_and_unchanged(self):
        with self.sessions() as db:
            initial = repo.create_document(db, fixture("legacy", "777", legacy=True))
            row_id = initial.id
        body = {"title":"Example Act 1985", "doc":"<p>Original  body.</p>", "tid":777}
        self.assertFalse(self.sink.exists("777"))
        with patch("app.services.legal_document_processor.legal_document_processor.generate_embeddings",
                   return_value=[0.5]*384) as mini, patch(
                   "app.services.multilingual_indexing_service.multilingual_embedding_service.embed",
                   return_value=[0.03125]*1024) as bge:
            self.assertEqual(self.sink.save("777", {}, body), "updated")
            self.assertEqual(self.sink.save("777", {}, dict(body,doc=" Original body. ")), "unchanged")
            self.assertEqual(self.sink.save("777", {}, dict(body, citation="Verified citation")), "metadata")
            self.assertEqual((mini.call_count,bge.call_count),(1,1))
            with self.assertRaises(Unavailable):
                self.sink.save("777", {}, dict(body,doc="<div></div>"))
            with self.assertRaises(Unavailable):
                self.sink.save("777", {}, dict(body,tid="778"))
            changed = dict(body,doc="Revised body.")
            with patch("app.services.acquisition_repository.multilingual_indexing_service.index_document",
                       return_value={"chunks_failed":1}), self.assertRaises(Pause):
                self.sink.save("777", {}, changed)
            with self.sessions() as db:
                self.assertEqual(db.query(LegalDocument).one().judgment_text,"Original body.")
                self.assertEqual(db.query(MultilingualIndex).one().chunk_text,"Original body.")
            self.assertEqual(self.sink.save("777", {}, changed), "updated")
            with self.sessions() as db:
                self.assertEqual(db.query(LegalDocument).one().id, row_id)
                self.assertEqual(db.query(MultilingualIndex).one().chunk_text,"Revised body.")

    def test_backfill_batches_and_repairs_only_corrupt_chunks(self):
        import numpy as np
        from scripts import backfill_multilingual_embeddings as worker
        from app.services.multilingual_embedding_service import multilingual_embedding_service as model
        with self.sessions() as db:
            private = fixture("private", "555", "Private")
            private.source = "upload"
            db.add_all([fixture("public", "123", "a"*7100), private])
            db.commit()
        vector = [0.03125]*1024
        with patch.object(worker, "SessionLocal", self.sessions), patch.object(
                model, "embed_batch", return_value=np.array([vector, vector])) as batch, patch.object(
                model, "embed", return_value=vector) as single:
            self.assertEqual(worker.backfill(batch=1), {"indexed": 1})
            batch.assert_called_once()
            self.assertEqual(worker.backfill(), {"ready": 1})
            single.assert_not_called()
            with self.sessions() as db:
                self.assertIsNone(db.get(LegalDocument, 2).multilingual_embedding)
                db.query(MultilingualIndex).filter_by(chunk_index=1).one().embedding_vector = "[0]"
                db.commit()
            single.side_effect = RuntimeError("offline")
            self.assertEqual(worker.backfill(), {"failed": 1})
            self.assertEqual(single.call_count, 2)
            with self.sessions() as db:
                self.assertEqual(db.get(LegalDocument, 1).indexing_status, "failed")
                self.assertEqual(db.query(LegalDocument).filter(repo.searchable_source()).count(), 0)
            single.side_effect = None
            self.assertEqual(worker.backfill(), {"indexed": 1})
            self.assertEqual(single.call_count, 3)
            with self.sessions() as db:
                self.assertEqual(db.query(LegalDocument).filter(repo.searchable_source()).count(), 1)
                db.get(LegalDocument, 1).multilingual_embedding = "[1]"
                db.commit()
            self.assertEqual(worker.backfill(), {"indexed": 1})
            self.assertEqual(single.call_count, 3)

    def test_deep_provision_beats_generic_chunk_across_languages(self):
        import numpy as np
        from app.services.multilingual_embedding_service import multilingual_embedding_service as model
        from app.services.multilingual_indexing_service import multilingual_indexing_service as index
        from app.services.multilingual_search_service import multilingual_search_service as search
        vectors = np.eye(2, 1024)
        with self.sessions() as db, patch.object(model, "embed_batch", return_value=vectors), patch.object(
                model, "embed", return_value=vectors[0].tolist()):
            doc = fixture("Illustrative order", "42", "Background. "*600 + "Section 19 applies here.")
            db.add(doc)
            db.flush()
            self.assertEqual(index.index_document(db, doc)["chunks_indexed"], 2)
            db.commit()
            for query in ("Section 19", "பிரிவு 19", "धारा 19"):
                result = search.search(db, query, official_only=True)
                self.assertEqual(result["total_results"], 1)
                row = result["results"][0]
                self.assertEqual(row["matched_chunk_index"], 1)
                self.assertIn("Section 19", row["matched_snippet"])
                self.assertEqual(row["source_url"], "https://indiankanoon.org/doc/42/")

    def test_legacy_excerpt_keeps_provider_reference_in_role_search(self):
        from app.api import judge
        from app.services.legal_research_service import LegalResearchService
        with self.sessions() as db, patch.object(judge.hybrid_search.ik, "search_judgments", return_value=[]), patch.object(
                judge.semantic_search_service, "search", return_value=[{"id": 1}]):
            doc = fixture("Public judgment", "257876", legacy=True)
            doc.description = "Provider excerpt"
            db.add(doc)
            db.commit()
            result = judge.list_judgments(query="Public judgment", db=db, current_user=None)
            self.assertEqual(result["data"][0]["id"], "257876")
            source = LegalResearchService._source(doc, None)
            self.assertEqual(source["indian_kanoon_id"], "257876")
            self.assertEqual(source["link"], doc.source)
