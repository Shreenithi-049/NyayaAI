import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.legal_document import LegalDocument
from app.models.multilingual_index import MultilingualIndex
from app.services.acquisition import Acquisition, Pause, Provider, exclusive, parse_page
from app.services.acquisition_repository import Repository

DAY = date(1990, 1, 1)


def page(first, total, *ids):
    return {"found": f"{first} - {first + len(ids) - 1} of {total}",
            "docs": [{"tid": i, "title": "Trial"} for i in ids]}


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.sink = Mock()
        self.sink.exists.return_value = False
        self.sink.save.return_value = "inserted"
        self.http = Mock()
        self.provider = Provider(self.http, "test")
        timer = patch("app.services.acquisition.time.sleep")
        timer.start()
        self.addCleanup(timer.stop)

    def job(self, budget=10000, end=DAY):
        return Acquisition(self.db, self.provider, self.sink, DAY, end, ["doctypes:judgments"], budget)

    def replies(self, *responses):
        self.http.post.side_effect = [
            httpx.Response(200, json=r) if isinstance(r, dict) else r for r in responses]

    def test_restart_mid_page_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.db"
            with exclusive(path):
                with self.assertRaises(Pause), exclusive(path):
                    pass
            self.db = sqlite3.connect(path)
            self.replies(page(1, 4, 11, 12), {"doc":"One"})
            with self.assertRaises(Pause):
                self.job(70).run()
            self.db.close()
            self.db = sqlite3.connect(path)
            self.replies({"doc":"Two"}, page(3, 4, 11, 13), {"doc":"Three"})
            result = self.job(160).run()
            self.assertEqual(result["spent"], 160)
            self.assertEqual(result["items"], {"inserted":3})
            self.assertEqual(self.http.post.call_args_list[3].kwargs["data"]["pagenum"], 1)
            self.assertEqual(self.job(160).run()["requests"], 5)
            self.assertEqual(self.db.execute("SELECT sum(skipped) FROM duplicate_counts").fetchone()[0], 1)
            self.db.close()

    def test_multi_page_no_document_cap(self):
        total = 125
        responses = []
        for start in range(1, total+1, 10):
            ids = range(start, min(start+10, total+1))
            responses.append(page(start, total, *ids))
            responses.extend({"doc": f"body {i}"} for i in ids)
        self.replies(*responses)
        status = self.job().run()
        self.assertEqual(status["items"], {"inserted":125})
        self.assertEqual(status["requests"], 138)
        self.assertEqual(status["state"], "finished")

    def test_result_drift_is_visible(self):
        self.sink.exists.return_value = True
        self.replies(page(1,3,1), page(2,4,2), page(3,3,3))
        self.assertEqual(self.job().run()["state"], "partial")

    def test_split_and_unresolved(self):
        self.sink.exists.return_value = True
        with patch("app.services.acquisition.PAGE_LIMIT", 1):
            self.replies(page(1, 2, 1), page(1, 2, 1), page(1, 1, 2))
            status = self.job(end=date(1990,1,2)).run()
        self.assertEqual(status["windows"], {"split":1, "done":1, "unresolved":1})
        self.assertEqual(status["state"], "partial")
        self.assertEqual(status["items"], {"existing":2})

    def test_limits_and_unavailable(self):
        self.replies(httpx.Response(429), page(1, 1, 8), httpx.Response(404))
        with self.assertRaises(Pause):
            self.job().run()
        self.assertEqual(self.http.post.call_count, 1)
        self.assertEqual(self.job().run()["items"], {"unavailable":1})
        self.replies({"doc":"Recovered"})
        self.assertEqual(self.job().run(True)["items"], {"inserted":1})

    def test_statute_phrase_without_date(self):
        self.replies({"found":"No matching results"})
        job = Acquisition(self.db, self.provider, self.sink, None, None, ["Example Act"], 50)
        self.assertEqual(job.run()["state"], "finished")
        self.assertEqual(self.http.post.call_args.kwargs["data"]["formInput"], "Example Act")

    def test_named_refresh_checks_known_ids_once(self):
        self.sink.exists.return_value = True
        self.sink.save.return_value = "unchanged"
        self.replies(page(1,1,5), page(1,1,5), {"doc":"Unchanged"})
        self.assertEqual(self.job().run()["items"], {"existing":1})
        for _ in range(2):
            refresh = Acquisition(self.db, self.provider, self.sink, DAY, DAY, ["doctypes:judgments"],
                                  100, refresh="check")
            self.assertEqual(refresh.run()["items"], {"unchanged":1})
        self.assertEqual(self.http.post.call_count,3)

    def test_empty_and_invalid(self):
        self.replies({"found":"No matching results"})
        self.assertEqual(self.job().run()["state"], "finished")
        for payload in ({}, page(2, 2, 1), page(1, 1, "bad"), {"error":"denied"}):
            with self.assertRaises(Pause):
                parse_page(payload, 0)

    def test_timeout_and_replay(self):
        self.replies(httpx.ReadTimeout("test"), page(1,1,1), {"doc":"content"})
        self.sink.save.side_effect = [RuntimeError("model"), "inserted"]
        with self.assertRaises(RuntimeError):
            self.job().run()
        result = self.job().run()
        self.assertEqual((result["requests"], result["spent"]), (3,120))
        self.assertEqual(result["state"], "finished")

    def test_real_repository_and_embedding_transaction(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        sessions = sessionmaker(bind=engine)
        self.sink = Repository(sessions)
        self.replies(page(1,1,4567), {"tid":4567,"publishdate":"1990-01-01",
            "title":"Section 7 in Example Act, 1990", "docsource":"Union of India - Section",
            "doc":"<p>Section 7. The Registrar shall maintain a register of notices.</p>"})
        with patch("app.services.acquisition_repository.multilingual_indexing_service.index_document",
                   return_value={"chunks_failed":1}):
            with self.assertRaises(Pause):
                self.job().run()
        with sessions() as db:
            self.assertEqual(db.query(LegalDocument).count(), 0)
        self.assertEqual(self.job().run()["items"], {"inserted":1})
        with sessions() as db:
            doc = db.query(LegalDocument).one()
            self.assertEqual((doc.external_id,doc.category.value,doc.indexing_status),("4567","ACT","completed"))
            self.assertEqual(db.query(MultilingualIndex).one().embedding_dim, 1024)
            from app.services.multilingual_search_service import multilingual_search_service
            result = multilingual_search_service.search(db, "Section 7", official_only=True)
            self.assertEqual(result["results"][0]["document_id"], doc.id)
        self.assertTrue(self.sink.exists("4567"))
        revision = {"tid":4567, "title":"Section 7 in Example Act, 1990",
                    "doc":"Section 7. The Registrar shall maintain a revised electronic register."}
        self.assertEqual(self.sink.save("4567", {}, revision), "updated")
        with sessions() as db:
            updated = db.query(LegalDocument).one()
            self.assertEqual(updated.id, 1)
            self.assertIn("revised electronic", db.query(MultilingualIndex).one().chunk_text)
            self.assertEqual(updated.year, 1990)
            hit = multilingual_search_service.search(db, "Section 7", official_only=True)
            self.assertEqual(hit["results"][0]["document_id"], updated.id)
        self.assertEqual(self.http.post.call_count,2)
