import io
import unittest
from unittest.mock import Mock, patch

import fitz
from fastapi import HTTPException, UploadFile

from app.services.private_analysis import analyze_upload
from app.services import document_service
from app.services.multilingual_document_service import multilingual_document_service


def upload(text):
    with fitz.open() as doc:
        doc.new_page().insert_text((50, 50), text)
        return UploadFile(filename="private.pdf", file=io.BytesIO(doc.tobytes()))


class PrivacyTests(unittest.TestCase):
    def test_unreadable_documents_then_recovery(self):
        with fitz.open() as pdf:
            pdf.new_page()
            blank = pdf.tobytes()
            locked = pdf.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="test-owner", user_pw="test-reader")
        for data in (b"",b"%PDF-broken",blank,locked):
            file = UploadFile(filename="input.pdf",file=io.BytesIO(data))
            with self.assertRaises(HTTPException) as error:
                analyze_upload(file,"Test","JUDGMENT",enable_ocr=False)
            self.assertIn(error.exception.status_code,(400,422))
            self.assertTrue(file.file.closed)
        result = analyze_upload(upload("Only this scan should be visible."),"Test","JUDGMENT",enable_ocr=False)
        self.assertFalse(result["stored"])
        self.assertIn("Only this scan",result["review_text"])

    def test_both_routes_process_only_current_pdf(self):
        db, tasks = Mock(), Mock()
        for func, extra in [(document_service.upload, {}),
                            (multilingual_document_service.upload_with_extraction,
                             dict(enable_ocr=False, background_tasks=tasks))]:
            for text in ("Respond within 30 days by 12/12/2026 under Section 18.", "Separate record."):
                file = upload(text)
                result = func(db=db, file=file, title="Private", category="JUDGMENT",
                              description=None, citation=None, year=None, court=None,
                              tags=None, admin=Mock(), **extra)
                self.assertTrue(file.file.closed)
                self.assertFalse(result["stored"])
                self.assertEqual(result["similar_cases"], [])
                self.assertIsNone(result["uploaded_document"]["id"])
                self.assertIn(text, result["uploaded_document"]["summary"])
                self.assertEqual([r["kind"] for r in result["recommendations"]],
                                 ["action","dates","references"] if "Respond" in text else ["review"])
        self.assertFalse(db.mock_calls)
        self.assertFalse(tasks.mock_calls)

    def test_issue_focus_selects_only_pdf_evidence(self):
        result = analyze_upload(upload("Hearing on 01/01/2025. Rent due 02/02/2025."),
                                "Private", "ACT", focus="Rent missingphrase")
        check = next(r for r in result["recommendations"] if r["kind"] == "dates")
        self.assertIn("Rent due", check["excerpt"])
        self.assertNotIn("missingphrase", str(result))

    def test_invalid_document_closes(self):
        file = UploadFile(filename="bad.pdf", file=io.BytesIO(b"invalid"))
        with self.assertRaises(HTTPException):
            analyze_upload(file, "bad", "ACT")
        self.assertTrue(file.file.closed)

    def test_private_translation_bypasses_storage(self):
        from app.services import cached_translation_service as service
        with patch.object(service, "_read") as read, patch.object(service, "_write") as write, \
                patch.object(service, "_translate_misses", return_value={"k": "translated"}):
            data = service._work(None, 1, {}, {0:"k"}, [], [], "ta", None, [], float("inf"))
            self.assertEqual(data["k"], "translated")
            read.assert_not_called()
            write.assert_not_called()

    def test_startup_recovers_jobs_without_seed_import(self):
        from app import main
        with patch.object(main, "SessionLocal") as session, \
                patch.object(main.background_processor, "recover_abandoned_jobs") as recover, \
                patch("app.services.dataset_loader.load_all") as seed:
            main._run_startup_maintenance()
            seed.assert_not_called()
            recover.assert_called_once_with(session.return_value, run_recovery=True)
            session.return_value.close.assert_called_once()
