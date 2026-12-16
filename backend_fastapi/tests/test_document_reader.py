import unittest
from unittest.mock import patch
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import document_reader
from app.middleware.auth import get_current_user
from app.models.legal_document import DocumentCategory, LegalDocument
from app.models.legal_entity import LegalEntity
from app.models.user import Role


class DocumentReaderTests(unittest.TestCase):
    def test_legacy_fallback_validates_identity_and_never_imports(self):
        from app.services import hybrid_search as hybrid
        engine = create_engine("sqlite://")
        LegalDocument.__table__.create(engine)
        LegalEntity.__table__.create(engine)
        with Session(engine) as db:
            row = LegalDocument(title="<b>Example</b> v Respondent", source_file="ik_21.json",
                                file_type="API", file_path="", category=DocumentCategory.JUDGMENT,
                                source="https://indiankanoon.org/doc/21/", description="Short excerpt")
            db.add(row)
            db.commit()
            user = SimpleNamespace(role=Role.LAWYER, email="lawyer@example.test")
            payload = {"tid": 21, "title": "Example v Respondent", "doc":
                       "<p>First &amp; second</p><script>bad()</script><p>Closing order</p>"}
            with patch.object(hybrid.ik, "request", return_value=payload) as request:
                result = document_reader.read_document(str(row.id), db, user)
                request.assert_called_once_with("doc/21/")
                self.assertEqual(result["text"], "First & second\n\nClosing order")
                self.assertEqual(result["text_kind"], "document")
                self.assertTrue(result["generated_pdf"])
                self.assertIsNone(row.judgment_text)
                self.assertFalse(db.dirty)
                from app.api.research import download_case_pdf
                response = download_case_pdf("21", db, user)
                self.assertTrue(response.body.startswith(b"%PDF"))
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertIsNone(row.pdf_path)
            for invalid in [dict(payload, tid=22), dict(payload, title="Unrelated case"),
                            dict(payload, doc="Short excerpt"), dict(payload, doc="")]:
                with patch.object(hybrid.ik, "request", return_value=invalid):
                    fallback = document_reader.read_document(str(row.id), db, user)
                    self.assertEqual(fallback["text_kind"], "excerpt")
                    self.assertEqual(fallback["title"], "Example v Respondent")
                    self.assertEqual(fallback["warning"], "sourceUnavailable")
            with patch.object(hybrid.ik, "request", side_effect=hybrid.SourceUnavailable("budgetReached")):
                self.assertEqual(document_reader.read_document(str(row.id), db, user)["warning"], "budgetReached")
            row.judgment_text = "Complete body."
            db.commit()
            with patch.object(hybrid, "full_document") as fetch:
                self.assertEqual(document_reader.read_document("ik-21", db, user)["text"], "Complete body.")
                fetch.assert_not_called()

    def test_encoded_highlights_and_comparison_signs(self):
        from app.services.legal_plaintext import plain
        self.assertEqual(plain("&lt;b&gt;A&lt;/b&gt; &amp; B &#167; 2"), "A & B § 2")
        malformed = "&lt;BLOCKQUOTE Provided that the following words survive.\n<p>Later order.</p>"
        self.assertIn("Provided that the following words survive.", plain(malformed))
        self.assertEqual(plain("2 < 4 and 6 > 5"), "2 < 4 and 6 > 5")

    def test_reader_requires_owner_for_private_text_and_retains_references(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        LegalDocument.__table__.create(engine)
        LegalEntity.__table__.create(engine)
        with Session(engine) as db:
            private = LegalDocument(
                title="Private upload", source_file="private.pdf", file_path="private.pdf",
                category=DocumentCategory.JUDGMENT, uploaded_by="owner@example.test", file_type="PDF",
                extracted_text="Page 1\nThe court read Section 12(3)(a).\fPage 2\nText in the file.",
            )
            public = LegalDocument(
                title="Public indexed record", source_file="public.json", file_path="public.json",
                category=DocumentCategory.ACT, file_type="JSON", description="Available excerpt",
            )
            db.add_all([private, public])
            db.flush()
            private_id, public_id = private.id, public.id
            db.add(LegalEntity(document_id=private_id, entity_type="PETITIONER",
                               entity_text="Anita Devi", is_uncertain=False))
            db.commit()

        app = FastAPI()
        app.include_router(document_reader.router, prefix="/api")

        def get_db():
            with Session(engine) as session:
                yield session

        app.dependency_overrides[document_reader.get_db] = get_db
        client = TestClient(app)
        private_url = f"/api/documents/{private_id}/reader"
        public_url = f"/api/documents/{public_id}/reader"
        self.assertEqual(client.get(private_url).status_code, 403)
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=Role.CIVILIAN, email="other@example.test")
        self.assertEqual(client.get(private_url).status_code, 404)
        self.assertEqual(client.get(public_url).json()["text_kind"], "excerpt")
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=Role.LAWYER, email="OWNER@example.test")
        detail = client.get(private_url).json()
        self.assertIn("Section 12(3)(a)", detail["reference_terms"])
        self.assertIn("Anita Devi", detail["protected_terms"])
        self.assertIn("\f", detail["text"])
        self.assertEqual(detail["text_kind"], "document")
        self.assertFalse(detail["has_pdf"])
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
