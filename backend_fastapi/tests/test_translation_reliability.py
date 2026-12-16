from concurrent.futures import Future
from threading import Event
import unittest
from unittest.mock import patch

from app.services import cached_translation_service as cache
from app.services.translation_service import TranslationBusy, TranslationTimedOut, _segments


class TranslationReliabilityTests(unittest.TestCase):
    def test_transient_translation_deduplicates_without_storage(self):
        with patch.object(cache, "_read") as read, patch.object(cache, "_write") as write, patch.object(
                cache.translation_service, "translate_batch", return_value=["अनुवाद"]) as translate:
            self.assertEqual(cache.translate_cached(None, 1, ["Example", "Example"], "hi", "en"),
                             ["अनुवाद", "अनुवाद"])
            translate.assert_called_once()
            read.assert_not_called()
            write.assert_not_called()

    def test_translation_coalesces_duplicates_and_bounds_distinct_work(self):
        started = Event()
        release = Event()
        key = object()

        def work():
            started.set()
            if not release.wait(5):
                raise AssertionError("Test did not release the translation worker")
            return "done"

        first = cache._submit(key, work, 1)
        try:
            self.assertTrue(started.wait(5))
            self.assertIs(cache._submit(key, lambda: "unexpected", 1), first)
            with self.assertRaises(TranslationBusy):
                cache._submit(object(), lambda: "over capacity", 1)
        finally:
            release.set()
        self.assertEqual(first.result(timeout=5), "done")

    def test_timeout_returns_without_publishing_a_partial_response(self):
        with patch.object(cache, "_read", return_value={}), patch.object(
            cache, "_submit", return_value=Future(),
        ), patch.object(cache, "get_settings") as settings:
            settings.return_value.TRANSLATION_TIMEOUT_SECONDS = 0.02
            settings.return_value.TRANSLATION_MAX_PENDING = 4
            with self.assertRaises(TranslationTimedOut):
                cache.translate_cached(object(), 1, ["English source"], "ta", "en")

    def test_expired_queued_work_stops_before_reading_or_inference(self):
        with patch.object(cache, "_read") as read:
            with self.assertRaises(TranslationTimedOut):
                cache._work(None, 1, {}, {}, [], [], "hi", None, [], 0)
        read.assert_not_called()

    def test_short_sentence_segmentation_retains_abbreviations_and_order(self):
        text = "Dr. Rao filed the report. The court heard both parties. The court heard both parties."
        self.assertEqual(_segments(text), [
            "Dr. Rao filed the report.", "The court heard both parties.", "The court heard both parties.",
        ])


if __name__ == "__main__":
    unittest.main()
