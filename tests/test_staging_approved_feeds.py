import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from app import db, staging_approved_feeds as feeds, staging_review_import as intake
from app.staging_preview import scope


class StagingApprovedFeedTests(unittest.TestCase):
    def test_preview_only_replay_and_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.db"
            with patch.object(db, "DB_PATH", path):
                db.init_db()
                feeds.import_approved_feeds()
                with closing(db.get_conn()) as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM grants").fetchone()[0], 0)
                with patch.object(intake, "STAGING_DB", path):
                    feeds.import_approved_feeds()
                    feeds.import_approved_feeds()
                    with closing(db.get_conn()) as conn:
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE " + scope(conn)).fetchone()[0], 264)
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE status!='draft' OR category NOT IN ('food','education')").fetchone()[0], 0)
                        self.assertEqual(conn.execute("SELECT count(*) FROM resource_source_records WHERE needs_review=1").fetchone()[0], 264)
                        self.assertEqual(dict(conn.execute("SELECT category,count(*) FROM grants GROUP BY category")), {"food":175,"education":89})
                        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                    self.assertEqual(len(list((path.parent / "review-backups").glob("*.sqlite"))), 2)

    def test_tampered_feed_and_wrong_scope_rejected(self):
        for field, value in (("sha256", "0" * 64), ("rows", 1), ("category", "medical"), ("checked", "2026-12-01")):
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                feeds.read_feed(replace(feeds.FEEDS[0], **{field: value}))
