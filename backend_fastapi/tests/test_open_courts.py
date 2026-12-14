import unittest
from unittest.mock import patch
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.services.open_courts import candidate, read_pdf
from app.repositories import document_repository as repo
from app.models.legal_document import LegalDocument, DocumentCategory
from app.services.repository_stats import repository_stats
from app.services.multilingual_embedding_service import multilingual_embedding_service
from app.services.legal_document_processor import legal_document_processor
from scripts.import_open_courts import publish
from scripts.daily_sync import rotation


class OpenCourtTests(unittest.TestCase):
    def setUp(self):
        self.record = candidate("supreme", "metadata/parquet/year=1950/metadata.parquet",
            dict(title="A versus B", path="1950_1_1_2", decision_date="02-05-1950",
                 citation="[1950] 1 SCR 1", court="Supreme Court of India"))
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.addCleanup(self.engine.dispose)

    def test_import_and_replay(self):
        with Session(self.engine) as db, patch.object(legal_document_processor, "generate_embeddings",
                return_value=[0.5]*384), patch.object(multilingual_embedding_service, "embed",
                return_value=[0.03125]*1024) as encoder:
            text = "Example full judgment."
            self.assertEqual(publish(db, self.record, text), "inserted")
            db.commit()
            self.assertEqual(publish(db, self.record, text), "existing")
            self.assertEqual(publish(db, dict(self.record, key="other"), text), "same_citation")
            self.assertEqual(publish(db, dict(self.record, key="other", citation=None), text), "same_text")
            encoder.assert_called_once()
            doc = repo.get_all(db)[0]
            self.assertIsNone(repo.provider_id(doc))
            self.assertIsNone(doc.external_id)
            self.assertEqual(doc.year, 1950)
            self.assertEqual(repository_stats(db)["indexed"], 1)
            with patch("app.core.database.SessionLocal",return_value=Session(self.engine)):
                self.assertEqual(rotation(0), [])
            doc.uploaded_by = "user"
            db.commit()
            self.assertEqual(repo.count(db),0)

    def test_cross_source(self):
        with Session(self.engine) as db:
            db.add(LegalDocument(source="indian_kanoon", external_id="859", source_file="ik.pdf",
                category=DocumentCategory.JUDGMENT, title="Case", judgment_text="same  text"))
            db.commit()
            self.assertEqual(publish(db,self.record,"same text"), "same_text")
            self.assertEqual(repo.count(db), 1)

    def test_high_court_identity_and_inconsistent_date(self):
        partition = "metadata/parquet/year=2024/court=33_10/bench=hc_cis_mas/metadata.parquet"
        row = dict(title="A v B", court="Madras High Court", cnr="ABC", decision_date="2024-10-21 00:00:00",
                   pdf_link="court/orders/ABC_1_2024-10-21.pdf")
        item = candidate("high",partition,row)
        self.assertIn("data/pdf/year=2024/court=33_10/bench=hc_cis_mas/ABC_1_2024-10-21.pdf", item["url"])
        self.assertIsNone(candidate("high",partition,dict(row,decision_date="2000-01-01")))
        with self.assertRaises(ValueError):
            read_pdf(b"<html>404</html>")

    def test_rotation_progress(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from types import SimpleNamespace
        from collections import Counter
        from scripts import import_open_courts as worker
        args = SimpleNamespace(limit=3, max_chars=None)
        with TemporaryDirectory() as folder, patch("app.services.open_courts.available_years",
                return_value=[2023,2024]), patch.object(worker, "high_courts",return_value=["10_8","33_10"]), patch.object(
                worker, "run",return_value=Counter()) as run, patch.object(worker, "RESERVE",0):
            for _ in range(3):
                worker.rotate(args,None,None,Path(folder)/"test.db")
            self.assertEqual([call.args[4:6] for call in run.call_args_list],
                             [(2024,None),(2024,"10_8"),(2023,None),(2023,"10_8"),(2024,None),(2024,"33_10")])
