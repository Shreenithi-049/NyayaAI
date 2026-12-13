import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import translation
from app.middleware.auth import get_current_user
from app.services.translation_service import TranslationBusy, TranslationService, TranslationTimedOut


class TranslationTests(unittest.TestCase):
    def test_same_language_preserves_exact_text_without_loading(self):
        service = TranslationService()
        with patch.object(service, "_load") as load:
            self.assertEqual(service.translate("  English text.\n", "en"), "  English text.\n")
        load.assert_not_called()

    def test_mixed_batch_preserves_order_and_skips_target_language(self):
        service = TranslationService()
        with patch.object(service, "_translate_group", return_value=["translated"]) as translate:
            result = service.translate_batch(["English text", "தமிழ் உரை"], "ta")
        self.assertEqual(result, ["translated", "தமிழ் உரை"])
        translate.assert_called_once_with(["English text"], "en", "ta", None)

    def test_rejects_invalid_input_and_busy_inference(self):
        service = TranslationService()
        with self.assertRaises(ValueError):
            service.translate_batch([" "], "en")
        with self.assertRaises(ValueError):
            service.translate_batch(["a" * 4000] * 4, "ta")
        with service._lock, self.assertRaises(TranslationBusy):
            service.translate("English", "ta", "en")

    def test_route_requires_authentication_and_returns_translation(self):
        app = FastAPI()
        app.include_router(translation.router, prefix="/api")
        client = TestClient(app)
        path = "/api/translation"
        request = {"texts": ["English text"], "target_language": "ta"}
        self.assertEqual(client.post(path, json=request).status_code, 403)
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1)
        app.dependency_overrides[translation.get_db] = lambda: SimpleNamespace(get_bind=lambda: None)
        with patch.object(translation, "translate_cached", return_value=["தமிழ் உரை"]):
            response = client.post(path, json=request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["translations"], ["தமிழ் உரை"])
        self.assertEqual(client.post(path, json={**request, "texts": []}).status_code, 422)
        with patch.object(translation, "translate_cached", side_effect=TranslationTimedOut):
            response = client.post(path, json=request)
        self.assertEqual(response.status_code, 504)


if __name__ == "__main__":
    unittest.main()
