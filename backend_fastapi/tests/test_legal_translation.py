from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models.translation_cache import TranslationCache
from app.services.cached_translation_service import translate_cached
from app.services.legal_translation import Glossary, legal_parts, load_glossary
from app.services.translation_service import TranslationUnavailable


class LegalTranslationTests(unittest.TestCase):
    def test_numbered_heading_clauses_and_currency_are_literals(self):
        parts = legal_parts("18. Orders\n(a) Pay ₹1,25,000.50; (b) retain records.", "en", "hi", load_glossary(), ())
        self.assertEqual([value for infer, value in parts if not infer], ["18.", "(a)", "₹1,25,000.50", "(b)"])
        self.assertEqual(legal_parts("Section 80GGC", "en", "hi", load_glossary(), ()),
                         [(False, "Section 80GGC")])

    def test_incomplete_batch_is_never_cached_as_source_text(self):
        with patch("app.services.cached_translation_service.translation_service.translate_batch", return_value=[]):
            with self.assertRaises(TranslationUnavailable):
                translate_cached(self.engine, 1, ["A source passage."], "ta")
        with Session(self.engine) as session:
            self.assertEqual(session.scalars(select(TranslationCache)).all(), [])

    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        TranslationCache.__table__.create(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_protected_references_and_glossary_bypass_inference(self):
        refs = (
            "AIR 2024 SC 10", "(2024) 2 SCC 3", "2024 SCC OnLine SC 111",
            "Section 12(3)(a)", "W.P. (C) No. 221/2024", "12/06/2024",
            "https://example.org/a?key=15", "Document ID XYZ-42", "Justice A. Kumar",
            "Rao v. Singh", "Petitioner: Anita Devi",
        )
        text = "\n".join(refs) + "\nburden of proof"
        with patch("app.services.cached_translation_service.translation_service.translate_batch") as infer:
            output = translate_cached(self.engine, 1, [text], "ta", "en", ("Rao v. Singh",))[0]
        self.assertEqual(output, "\n".join(refs) + "\nநிரூபிக்கும் பொறுப்பு")
        infer.assert_not_called()

    def test_overlapping_terms_and_references_preserve_the_full_span(self):
        parts = legal_parts("Section 12(3) of Act 4", "en", "ta", load_glossary(), ("12(3) of Act 4",))
        self.assertEqual(parts, [(False, "Section 12(3) of Act 4")])

    def test_cache_reuses_duplicates_and_never_serves_a_different_user(self):
        with patch("app.services.cached_translation_service.translation_service.translate_batch",
                   side_effect=[["first"], ["second"]]) as infer:
            self.assertEqual(translate_cached(self.engine, 1, ["English", "English"], "ta"), ["first", "first"])
            self.assertEqual(translate_cached(self.engine, 1, ["English"], "ta"), ["first"])
            self.assertEqual(translate_cached(self.engine, 2, ["English"], "ta"), ["second"])
        self.assertEqual(infer.call_count, 2)
        with Session(self.engine) as session:
            rows = session.scalars(select(TranslationCache)).all()
            self.assertEqual({row.user_id for row in rows}, {1, 2})
            self.assertTrue(all(len(row.source_hash) == 64 and row.created_at for row in rows))

    def test_cache_invalidates_with_source_model_glossary_or_protection_change(self):
        with patch("app.services.cached_translation_service.translation_service.translate_batch",
                   return_value=["translated"]) as infer, patch(
            "app.services.cached_translation_service.load_glossary",
            side_effect=[Glossary((), "a"), Glossary((), "a"), Glossary((), "b"),
                         Glossary((), "b"), Glossary((), "b")],
        ), patch("app.services.cached_translation_service.checkpoint_identity",
                 side_effect=[("model", "1", ""), ("model", "1", ""), ("model", "1", ""),
                              ("model", "2", ""), ("model", "2", "")]):
            translate_cached(self.engine, 1, ["English"], "ta")
            translate_cached(self.engine, 1, ["English changed"], "ta")
            translate_cached(self.engine, 1, ["English"], "ta")
            translate_cached(self.engine, 1, ["English"], "ta")
            translate_cached(self.engine, 1, ["English"], "ta", protected_terms=("X",))
        self.assertEqual(infer.call_count, 5)

    def test_failing_inference_does_not_write_cache(self):
        with patch("app.services.cached_translation_service.translation_service.translate_batch",
                   side_effect=TranslationUnavailable("offline")):
            with self.assertRaises(TranslationUnavailable):
                translate_cached(self.engine, 1, ["English"], "ta")
        with Session(self.engine) as session:
            self.assertEqual(session.scalars(select(TranslationCache)).all(), [])

    def test_configurable_glossary_content_changes_its_effective_version(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "glossary.json"
            with patch("app.services.legal_translation.get_settings") as settings:
                settings.return_value.TRANSLATION_GLOSSARY_PATH = str(path)
                path.write_text('{"version":"1","entries":[]}', encoding="utf-8")
                first = load_glossary()
                path.write_text('{"version":"1","entries":[{"en":"court","ta":"நீதிமன்றம்","hi":"अदालत"}]}', encoding="utf-8")
                second = load_glossary()
                self.assertNotEqual(first.version, second.version)
                self.assertEqual(legal_parts("court", "en", "hi", second, ()), [(False, "अदालत")])
