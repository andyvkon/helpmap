import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import db, staging_open_batch as batch, staging_review_import as intake
from app.staging_preview import scope


class NYCStagingESOLTests(unittest.TestCase):
    def test_guard_scope_and_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.db"
            with patch.object(db, "DB_PATH", path):
                db.init_db()
                batch.import_nyc_esol_batch()
                with db.get_conn() as conn:
                    self.assertEqual(conn.execute("SELECT count(*) FROM grants").fetchone()[0], 0)
                with patch.object(intake, "STAGING_DB", path):
                    batch.import_nyc_esol_batch()
                    batch.import_nyc_esol_batch()
                    with db.get_conn() as conn:
                        rows = conn.execute("SELECT status,category FROM grants").fetchall()
                        self.assertEqual([tuple(r) for r in rows], [("draft", "education")] * 5)
                        self.assertEqual(conn.execute("SELECT count(*) FROM grants WHERE " + scope(conn)).fetchone()[0], 5)
                        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
    def test_bad_projection_hash_rejected(self):
        with patch.object(batch, "NYC_SHA256", "0" * 64):
            with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                batch.nyc_batch_text()
