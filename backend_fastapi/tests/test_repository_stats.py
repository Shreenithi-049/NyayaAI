import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api import documents
from app.core.database import Base, get_db
from app.middleware.auth import get_current_user
from app.models.legal_document import LegalDocument, DocumentCategory
from app.models.multilingual_index import MultilingualIndex
from app.services.repository_stats import repository_stats, model


class RepositoryStatsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "repo.db"
        self.engine = create_engine("sqlite:///" + str(self.path), connect_args={"check_same_thread": False})
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.addCleanup(self.db.close)

    def test_route_and_counts(self):
        app = FastAPI()
        app.include_router(documents.router)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: object()
        client = TestClient(app)
        empty = client.get("/documents/stats").json()["data"]
        self.assertEqual(empty["acquired"], 0)
        self.assertIsNone(empty["lastSuccessfulSync"])
        self.assertIsNone(empty["duplicatesSkipped"])
        self.assertFalse(Path(str(self.path)+".acquisition.db").exists())
        for tid, state in [("12","completed"), ("012","pending"), ("13","failed"), ("14","pending"),
                           ("15","completed"), ("mock","failed"), ("16","failed")]:
            self.db.add(LegalDocument(source="upload" if tid=="16" else "indian_kanoon",
                external_id=tid, source_file=tid, title="Hidden text", indexing_status=state,
                category=DocumentCategory.ACT, court="Court" if tid=="12" else None,
                multilingual_embedding="[1]", year=2001 if tid=="12" else None))
        self.db.flush()
        self.db.add(MultilingualIndex(document_id=1, chunk_index=0, chunk_text="Text",
            content_hash="abc", embedding_dim=1024, embedding_vector="[1]",
            model_name=model.model_name, document_language="en"))
        self.db.commit()
        result = client.get("/documents/stats").json()["data"]
        self.assertEqual([result[k] for k in ("acquired","indexed","pending","failed","aliases","chunks")],
                         [4,1,2,1,1,1])
        for key in ("years","categories","courts"):
            self.assertEqual(sum(r["count"] for r in result[key]),4)
        self.assertNotIn("Hidden text",str(result))
        self.assertTrue(result["latestAcquisition"])

    def test_checkpoint(self):
        db = sqlite3.connect(str(self.path)+".acquisition.db")
        db.executescript("""
        CREATE TABLE items(state TEXT);
        INSERT INTO items VALUES ('existing'),('updated');
        CREATE TABLE duplicate_counts(skipped INTEGER);
        INSERT INTO duplicate_counts VALUES (3);
        CREATE TABLE daily_runs(day TEXT, started TEXT, success TEXT, state TEXT);
        INSERT INTO daily_runs VALUES ('1','2026-12-10 02:00:00','2026-12-10 03:00:00','finished'),
                                      ('2','2026-12-11 02:00:00',NULL,'paused');
        """)
        db.close()
        result = repository_stats(self.db)
        self.assertEqual(result["duplicatesSkipped"],4)
        self.assertEqual(result["syncState"],"paused")
        self.assertEqual(result["lastSuccessfulSync"],"2026-12-10T03:00:00Z")
