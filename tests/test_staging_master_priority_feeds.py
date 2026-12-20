"""Verify the master-derived cohorts are pinned and remain draft-only and replay-safe."""
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from app import db, staging_approved_feeds as feeds, staging_review_import as intake
from app.staging_preview import scope

class MasterPriorityFeedTests(unittest.TestCase):
    def test_master_cohorts_are_draft_only_and_replay_safe(self):
        batch = tuple(f for f in feeds.FEEDS if f.file.startswith("master_20261220_"))
        self.assertEqual(sum(f.rows for f in batch), 1202)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.db"
            with patch.object(db, "DB_PATH", path), patch.object(feeds, "FEEDS", batch):
                db.init_db()
                feeds.import_approved_feeds()  # no staging authorization yet
                with closing(db.get_conn()) as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM grants").fetchone()[0], 0)
                with patch.object(intake, "STAGING_DB", path):
                    feeds.import_approved_feeds()
                    feeds.import_approved_feeds()
                    with closing(db.get_conn()) as conn:
                        self.assertEqual(dict(conn.execute("SELECT category,count(*) FROM grants GROUP BY category")), {
                            "benefits":893, "disability":62, "jobs":44, "utility":10, "wic":191
                        })
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE status!='draft'").fetchone()[0], 0)
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE " + scope(conn)).fetchone()[0], 1200)
                        self.assertEqual(conn.execute("SELECT count(*) FROM resource_source_records WHERE needs_review=1").fetchone()[0], 1200)
                        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
