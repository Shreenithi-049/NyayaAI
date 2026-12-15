import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import BackgroundTasks
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.legal_document import LegalDocument
from app.models.multilingual_index import MultilingualIndex
from app.services import search_growth as growth
from app.services.legal_document_processor import legal_document_processor
from app.services.multilingual_embedding_service import multilingual_embedding_service
from app.api.research import search_cases


@patch.dict(os.environ,IK_ALLOW_DOCUMENT_RETENTION="1",IK_AUTO_IMPORT="1",IK_INTERACTIVE_BUDGET_PAISE="100")
class GrowthTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine)
        for p in (patch.object(growth,"free_account",return_value=False),
                  patch.object(growth,"SessionLocal",self.sessions),
                  patch.object(growth.shutil,"disk_usage",return_value=SimpleNamespace(free=6*1024**3)),
                  patch.object(legal_document_processor,"generate_embeddings",return_value=[0.1]*384),
                  patch.object(multilingual_embedding_service,"embed",return_value=[0.1]*1024)):
            p.start()
            self.addCleanup(p.stop)
        self.hits = [dict(origin="local",id=4),dict(origin="live",doc_id="0099"),
                     dict(origin="live",doc_id="99"),dict(origin="live",doc_id="100")]
        self.body = dict(doc_id="99",title="Applicant v Respondent",court="Supreme Court",
                         judgment_text="The appeal on the purchase agreement is dismissed.")

    def test_search_to_repository(self):
        tasks = BackgroundTasks()
        with patch("app.api.research.hybrid_search.retrieve",return_value={"results":self.hits}), self.sessions() as db:
            search_cases("purchase agreement",source="all",start=None,end=None,db=db,
                         current_user=object(),background_tasks=tasks)
        self.assertEqual(len(tasks.tasks),1)
        task = tasks.tasks[0]
        self.assertEqual(task.args, (["99","100"],))
        with patch.object(growth.ik,"fetch_document_metadata",return_value=self.body) as fetch:
            task.func(["99"])
            growth.import_first_new(["99"])
            fetch.assert_called_once_with("99",report_failure=True)
        with self.sessions() as db:
            doc = db.query(LegalDocument).one()
            self.assertEqual(doc.judgment_text,self.body["judgment_text"])
            self.assertEqual(doc.indexing_status,"completed")
            self.assertIsNone(doc.pdf_path)
            self.assertEqual(db.query(MultilingualIndex).one().document_id,doc.id)
            self.assertIsNotNone(growth.repo.get_by_external_id(db,"99"))

    def test_opt_out_and_local_only(self):
        for flag in ("IK_ALLOW_DOCUMENT_RETENTION","IK_AUTO_IMPORT","IK_INTERACTIVE_BUDGET_PAISE"):
            tasks = BackgroundTasks()
            with patch.dict(os.environ,{flag:"0"}):
                growth.schedule(tasks,self.hits)
                self.assertFalse(tasks.tasks)
        with patch("app.api.research.hybrid_search.retrieve",return_value={"results":self.hits}):
            search_cases("agreement",source="local",start=None,end=None,background_tasks=tasks)
            self.assertFalse(tasks.tasks)

    def test_free_account_needs_retention_and_imports_unique_page(self):
        tasks = BackgroundTasks()
        with patch.dict(os.environ, IK_INTERACTIVE_BUDGET_PAISE="0"), patch.object(growth, "free_account", return_value=True):
            with patch.dict(os.environ, IK_ALLOW_DOCUMENT_RETENTION="0"):
                growth.schedule(tasks, self.hits)
                self.assertFalse(tasks.tasks)
            growth.schedule(tasks, self.hits)
            with patch.object(growth.ik, "fetch_document_metadata",
                              side_effect=lambda tid, **kw: dict(self.body, doc_id=tid)) as fetch:
                for _ in range(2):
                    tasks.tasks[0].func(*tasks.tasks[0].args)
                self.assertEqual(fetch.call_count, 2)
        with self.sessions() as db:
            self.assertEqual(db.query(LegalDocument).count(), 2)
            self.assertEqual(db.query(MultilingualIndex).count(), 2)

    def test_limit_counts_fetches_only(self):
        with patch.dict(os.environ, IK_IMPORT_LIMIT="2"), patch.object(
                growth.ik, "fetch_document_metadata", side_effect=lambda tid, **kw: dict(self.body,doc_id=tid)) as fetch:
            growth.import_ranked(["99","99","100","101"])
            self.assertEqual(fetch.call_count,2)
            growth.import_ranked(["99","100","101"])
            self.assertEqual(fetch.call_count,3)
            with patch.dict(os.environ, IK_IMPORT_LIMIT="invalid"):
                growth.import_ranked(["102"])
            self.assertEqual(fetch.call_count,3)

    def test_disk_and_rollback(self):
        with patch.object(growth.ik,"fetch_document_metadata",return_value=self.body) as fetch:
            with patch.object(growth.shutil,"disk_usage",return_value=SimpleNamespace(free=1)):
                growth.import_first_new(["99"])
                fetch.assert_not_called()
            with patch.object(multilingual_embedding_service,"embed",side_effect=RuntimeError):
                growth.import_first_new(["99"])
            self.assertEqual(fetch.call_count,1)
        with self.sessions() as db:
            self.assertFalse(db.query(LegalDocument).count())
            self.assertFalse(db.query(MultilingualIndex).count())
