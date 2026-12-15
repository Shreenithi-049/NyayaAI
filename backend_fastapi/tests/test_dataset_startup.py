import os
import unittest
from unittest.mock import Mock, patch

from app.services import dataset_loader as loader, search_growth, indian_kanoon_service as ik
from app.services.ik_transport import SourceUnavailable


class StartupSyncTests(unittest.TestCase):
    @patch.dict(os.environ, IK_SEED_DOMAIN="", IK_SEED_TOPIC="", IK_SEED_QUERIES="2")
    @patch.object(loader, "settings", INDIAN_KANOON_API_TOKEN="test")
    @patch.object(search_growth, "enabled", return_value=True)
    @patch.object(search_growth, "import_ranked")
    @patch.object(ik, "search_judgments")
    def test_manual_seed(self, search, publish, enabled, settings):
        loader.load_all(Mock())
        search.assert_not_called()
        os.environ["IK_SEED_DOMAIN"] = "motor vehicle"
        search.side_effect = [[dict(doc_id="123")], SourceUnavailable("sourceUnavailable")]
        loader.load_all(Mock())
        self.assertEqual(search.call_count, 2)
        publish.assert_called_once_with(["123"])
        enabled.return_value = False
        loader.load_all(Mock())
        self.assertEqual(search.call_count, 2)

    def test_missing_token_skips_local_import(self):
        with patch.object(loader, "settings", INDIAN_KANOON_API_TOKEN=""), \
                patch.object(loader, "_load_from_local") as local:
            loader.load_all(Mock())
            local.assert_not_called()
