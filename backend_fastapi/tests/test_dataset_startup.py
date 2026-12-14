import unittest
from unittest.mock import Mock, patch

import httpx
from app.services import dataset_loader as loader


def reply(status=200):
    return httpx.Response(status, request=httpx.Request("POST", "https://example.org"),
                          json={"docs": [{"tid": 123}]})


class StartupSyncTests(unittest.TestCase):
    def run_sync(self, responses):
        with patch("httpx.Client") as client, patch.object(loader.time, "sleep"), \
                patch.object(loader, "_upsert_api_doc", return_value=1), \
                patch.object(loader, "_API_QUERIES", [("first", None), ("second", None)]):
            post = client.return_value.__enter__.return_value.post
            post.side_effect = responses
            return loader._load_from_api(Mock(), "test"), post.call_count

    def test_disconnect_then_dns_failure_stops_batch(self):
        self.assertEqual(self.run_sync([httpx.RemoteProtocolError("disconnect"),
                                        httpx.ConnectError("getaddrinfo failed")]), (0, 2))

    def test_recovery_continues(self):
        self.assertEqual(self.run_sync([httpx.ConnectError("dns"), reply(), reply()]), (2, 3))

    def test_rate_limit_keeps_previous_insert(self):
        self.assertEqual(self.run_sync([reply(), reply(429)]), (1, 2))

    def test_missing_token_skips_local_import(self):
        with patch.object(loader, "settings", INDIAN_KANOON_API_TOKEN=""), \
                patch.object(loader, "_load_from_local") as local:
            loader.load_all(Mock())
            local.assert_not_called()
