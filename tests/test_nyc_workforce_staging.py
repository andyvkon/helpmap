import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db, staging_open_batch as batch, staging_review_import as intake
from app.staging_preview import scope


class WorkforceStagingTest(unittest.TestCase):
    def test_locked_scope_duplicate_address_and_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.db"
            with patch.object(db, "DB_PATH", path):
                db.init_db()
                batch.import_workforce_batch()
                with db.get_conn() as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM grants").fetchone()[0], 0)
                    conn.execute("INSERT INTO grants(title,category,address,city,status,lat,lng,state) VALUES "
                                 "('Existing office','jobs','400 East Fordham Road','Bronx','published',40.86,-73.89,'NY')")
                with patch.object(intake, "STAGING_DB", path):
                    batch.import_workforce_batch()
                    batch.import_workforce_batch()
                    with db.get_conn() as conn:
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE status='published'").fetchone()[0], 1)
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE status='draft' AND category='jobs'").fetchone()[0], 10)
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE " + scope(conn)).fetchone()[0], 11)
                        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
    def test_checksum(self):
        with patch.object(batch, "WORKFORCE_SHA256", "0" * 64):
            with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                batch.workforce_batch_text()
