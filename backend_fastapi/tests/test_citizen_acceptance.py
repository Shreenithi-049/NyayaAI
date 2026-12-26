import unittest
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import documents, module2, document_reader
from app.core.database import Base, get_db
from app.middleware.auth import get_current_user
from app.models.user import Role
from app.models.legal_document import LegalDocument, DocumentCategory
from app.repositories import document_repository
from app.services.module2 import analyze
from app.services.module2_reading import explanation, respond


class Acceptance(unittest.TestCase):
    def test_duties_and_context(self):
        text = "--- Page 2 ---\nThe buyer shall pay within 14 days. The seller shall deliver the goods."
        result = analyze(text,"contract")
        keys, _ = respond(result,"What deadlines apply?")
        self.assertEqual(len(keys),1)
        self.assertEqual(respond(result,"Which page?",keys)[0], keys)
        self.assertEqual(result["sources"][keys[0]]["page_marker"],"2")
        self.assertEqual(respond(analyze("Other content only.","contract"),"Which page?",keys)[0],[])
        self.assertTrue(explanation(result))
        self.assertFalse(analyze("The claimant alleged payment was due within 10 days.","petition")["sections"].get("deadlines"))

    def test_title_alias_requires_unique_spelling(self):
        from unittest.mock import MagicMock
        from app.services.hybrid_search import title_alias
        db = MagicMock()
        rows = db.query.return_value.filter.return_value.yield_per
        rows.return_value = [("Raman Kumar vs State",)]
        for query in ["ராமன் குமார்","रामन कुमार"]:
            self.assertIsNone(title_alias(db,query))  # short signatures are ambiguous
        rows.return_value = [("Ramachandra Kumar vs State",)]
        self.assertEqual(title_alias(db,"रामचंद्र कुमार"), "ramachandra kumar")
        rows.return_value.append(("Ramachandra Kumaar vs State",))
        self.assertIsNone(title_alias(db,"रामचंद्र कुमार"))

    def test_compound_word_is_not_a_provision(self):
        from unittest.mock import patch
        from app.services.hybrid_search import english_query
        with patch("app.services.cached_translation_service.translation_service.translate_batch", side_effect=RuntimeError):
            self.assertEqual(english_query("சொத்து பாகப்பிரிவு"), "சொத்து பாகப்பிரிவு")
            self.assertEqual(english_query("பிரிவு ௨"), "section 2")

    def test_heading_precedes_incidental_court_mention(self):
        from unittest.mock import patch
        from fastapi import Response
        for title in ("Agreement", "ஒப்பந்தம்", "अनुबंध"):
            request = module2.PrivateRequest(text=title+"\nThe buyer shall provide written notice.",
                                             title="scan.pdf",category="JUDGMENT")
            with patch.object(module2,"_review") as review:
                module2.private_review(request,Response(),None)
                self.assertEqual(review.call_args.args[2],"contract")

    def test_year_and_topical_evidence(self):
        from app.services.query_intelligence import score, understand
        self.assertEqual(understand("judgments involving contracts 2018").end,2018)
        self.assertEqual(understand("judgments under Example Act 2018").end,9999)
        plan = understand("damages for delayed delivery")
        row = dict(title="Damages",display_document_type="statutory_provision")
        self.assertIsNone(score(plan,row,.91))
        self.assertTrue(score(plan,dict(row,description="Delayed delivery"),.91))

    def test_chunk_alignment(self):
        from app.services.module2 import passages
        text = "word " * 179 + "extraordinary payment obligation."
        chunks = list(passages(text))
        self.assertEqual(" ".join(line for _,line in chunks),text)
        for start, line in chunks:
            self.assertEqual(text[start:start+len(line)],line)

    def test_scoped_conversation(self):
        from app.api import citizen_chat
        from app.services import citizen_chat_service as chat
        from unittest.mock import patch
        app = FastAPI()
        app.include_router(citizen_chat.router)
        app.dependency_overrides[get_db] = lambda: None
        user = SimpleNamespace(id=501,role=Role.CIVILIAN)
        app.dependency_overrides[get_current_user] = lambda: user
        client = TestClient(app)
        plan = chat.TurnPlan(intent="general",language="en",reply="Hello",query="")
        with patch.object(chat,"generate_chat_output",return_value=plan) as model:
            response = client.post("/citizen/assistant",json=dict(question="Hello",history=[
                dict(role="user",content="synthetic history"),dict(role="assistant",content="prior answer")]))
            self.assertEqual(response.status_code,200)
            user = SimpleNamespace(id=502,role=Role.CIVILIAN)
            self.assertEqual(client.post("/citizen/assistant",json=dict(question="Hello")).status_code,200)
            self.assertEqual(model.call_args.args[1]["history"],[])
            user = SimpleNamespace(id=503,role=Role.JUDGE)
            self.assertEqual(client.post("/citizen/chat",json=dict(question="Hello")).status_code,403)

    def test_reader_identity_and_delete(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        app = FastAPI()
        for router in (module2.router,document_reader.router,documents.router):
            app.include_router(router)
        user = SimpleNamespace(id=1,email="a@example.test",role=Role.CIVILIAN)
        with Session(engine) as db:
            db.add(LegalDocument(title="Private",source="upload",source_file="sample.pdf",
                   uploaded_by=user.email,category=DocumentCategory.JUDGMENT,
                   judgment_text="The appeal is dismissed."))
            db.commit()
            app.dependency_overrides[get_db] = lambda: db
            app.dependency_overrides[get_current_user] = lambda: user
            client = TestClient(app)
            path = "/documents/1/intelligence"
            self.assertEqual(client.get(path).status_code,200)
            self.assertEqual(document_repository.count(db),0)
            user = SimpleNamespace(id=2,email="b@example.test",role=Role.CIVILIAN)
            for suffix in ("intelligence","reader","download"):
                self.assertEqual(client.get("/documents/1/"+suffix).status_code,404)
            self.assertEqual(client.post(path,json={}).status_code,404)
            self.assertEqual(client.delete("/documents/1").status_code,403)
            self.assertEqual(db.query(LegalDocument).count(),1)
