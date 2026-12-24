"""Malformed private aggregate counts must not masquerade as usage."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import aggregate_analytics as a


class AggregateAnalyticsReadBoundsTests(unittest.TestCase):
    def test_hourly_cap_on_current_and_comparison_reads(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "aggregate-events.sqlite3"
            with patch.dict(os.environ, {"HELPMAP_ANALYTICS_DB": str(path)}):
                assert a.initialize_and_purge()
                now = a.hour()
                for entries, expected in (
                    ([(now,"map_view","all",10000),(now,"search_click","all",10000)],20000),
                    ([(now,"map_view","all",10000),(now,"search_click","all",10001)],None),
                    ([(now,"map_view","all",9223372036854775807)],None),
                    ([(now-25,"map_view","all",20001),(now,"search_click","all",100)],None),
                    ([(now-1,"map_view","all",20000),(now,"search_click","all",20000)],40000),
                ):
                    with self.subTest(entries=entries):
                        with sqlite3.connect(path) as conn:
                            conn.execute("DELETE FROM aggregate_events_v2")
                            conn.executemany("INSERT INTO aggregate_events_v2 VALUES(?,?,?,?)",entries)
                        summary = a.summary(24)
                        if expected is None:
                            self.assertEqual(summary["status"], "unavailable")
                            self.assertNotIn("event_counts", summary)
                            self.assertNotIn("previous_event_counts", summary)
                        else:
                            self.assertEqual(summary["status"], "enabled")
                            self.assertEqual(sum(summary["event_counts"].values()), expected)
