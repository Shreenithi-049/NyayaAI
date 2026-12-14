import sqlite3
import unittest
from datetime import date
from unittest.mock import Mock, patch

from scripts import daily_sync as sync


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.api, self.sink = Mock(), Mock()
        self.sink.save.return_value = "updated"
        self.sample = Mock(return_value=[(8, "123", "Old")])
        clock = patch.object(sync, "today", return_value=date(2026, 12, 10))
        self.day = clock.start()
        self.addCleanup(clock.stop)

        def post(path, data, reserve):
            if path == "search/":
                reserve(50)
                return {"found": "No matching results"}
            reserve(20)
            return {"doc": "Revised"}

        self.api.post.side_effect = post

    def tick(self, limit=300):
        return sync.tick(self.db, self.api, self.sink, limit, self.sample)

    def latest(self):
        return self.db.execute("SELECT * FROM daily_runs ORDER BY day DESC LIMIT 1").fetchone()

    def test_once_and_gap(self):
        self.assertEqual(self.tick(), "finished")
        self.assertTrue(self.latest()["success"])
        self.assertEqual(self.tick(), "idle")
        self.assertEqual(self.api.post.call_count, 6)
        self.sink.save.assert_called_once()
        self.day.return_value = date(2026, 12, 23)
        self.assertEqual(self.tick(), "finished")
        self.sample.assert_called_with(8)
        self.assertEqual(self.latest()["lo"], "2026-12-04")

    def test_budget_recovery(self):
        self.assertEqual(self.tick(70), "paused")
        self.assertIsNone(self.latest()["success"])
        self.db.execute("UPDATE daily_runs SET retry=0")
        self.assertEqual(self.tick(70), "paused")
        self.day.return_value = date(2026, 12, 11)
        self.db.execute("UPDATE daily_runs SET retry=0")
        self.assertEqual(self.tick(), "finished")
        self.assertEqual(dict(self.db.execute("SELECT * FROM daily_cost")),
                         {"2026-12-10": 70, "2026-12-11": 200})
        self.sink.save.assert_called_once()

    def test_crash_after_fetch(self):
        self.sink.save.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.tick()
        self.assertEqual(self.latest()["state"], "running")
        self.sink.save.side_effect = None
        self.assertEqual(self.tick(), "finished")
        self.assertEqual(self.api.post.call_count, 6)
        self.sample.assert_called_once()

    def test_throttled(self):
        self.api.post.side_effect = sync.Pause("HTTP 429. Respect Retry-After: 8000")
        before = sync.time.time()
        self.assertEqual(self.tick(), "paused")
        self.assertGreaterEqual(self.latest()["retry"], before+8000)
        self.assertEqual(self.tick(), "idle")

    def test_partial(self):
        self.api.post.side_effect = [{"doc": ""}] + [{"found": "No matching results"}]*5
        self.assertEqual(self.tick(), "partial")
        self.assertIsNone(self.latest()["success"])

    def test_new_hit_and_rotated_duplicate(self):
        self.api.post.side_effect = [
            {"doc": "Revision"},
            {"found": "1 - 2 of 2", "docs": [{"tid": 123}, {"tid": 456, "title": "New"}]},
            {"doc": "New text"},
        ] + [{"found": "No matching results"}]*4
        self.assertEqual(self.tick(), "finished")
        self.assertEqual([call.args[0] for call in self.sink.save.call_args_list], ["123", "456"])
