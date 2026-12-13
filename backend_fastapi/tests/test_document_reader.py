import unittest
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
