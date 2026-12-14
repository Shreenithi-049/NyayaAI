import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.legal_document import DocumentCategory, LegalDocument
from app.repositories import document_repository as repository


class RepositorySourcesTests(unittest.TestCase):
    def test_repository_excludes_existing_and_future_uploads_without_erasing_analysis(self):
        engine = create_engine("sqlite://")
        LegalDocument.__table__.create(engine)
        with Session(engine) as session:
            def add(name, **metadata):
                doc = LegalDocument(title=name, source_file=name, file_path=name,
                                    category=DocumentCategory.ACT, **metadata)
                session.add(doc)
                session.flush()
                return doc.id

            old = add("old.pdf", uploaded_by="owner@example.test", embedding="[1,2]")
            api = add("case.pdf", source="indian_kanoon", external_id="123", uploaded_by="indian_kanoon")
            legacy = add("legacy", source="https://indiankanoon.org/doc/124/")
            self.assertEqual(repository.count(session), 2)
            new = add("new.pdf", uploaded_by="admin@example.test")
            add("unknown.json", file_type="JSON")
            add("user-owned.pdf", source="indian_kanoon", external_id="125", uploaded_by="owner@example.test")
            self.assertIsNone(repository.get_by_external_id(session, "125"))
            session.commit()
            from unittest.mock import patch
            from sqlalchemy.orm import sessionmaker
            from scripts.daily_sync import rotation
            with patch("app.core.database.SessionLocal", sessionmaker(bind=engine)):
                self.assertEqual([tid for _, tid, _ in rotation(0)], ["123", "124"])
                self.assertEqual([tid for _, tid, _ in rotation(api)], ["124", "123"])
            add("unverified", source="https://indiankanoon.org.example.test/doc/125/")
            self.assertEqual({doc.id for doc in repository.get_all(session)}, {api, legacy})
            self.assertEqual({doc.id for doc in repository.get_by_category(session, DocumentCategory.ACT)}, {api, legacy})
            self.assertEqual(repository.count(session), 2)
            self.assertIsNone(repository.get_official_by_id(session, old))
            self.assertIsNone(repository.get_official_by_id(session, new))
            self.assertEqual(repository.get_by_id(session, old).embedding, "[1,2]")
        engine.dispose()
