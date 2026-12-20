import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from app import db, staging_review_import as intake, staging_seattle_food as pilot
from test_staging_review_import import batch


class SeattleFoodPilotTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "data.db"
        for module, attr in ((db, "DB_PATH"), (intake, "STAGING_DB")):
            guard = patch.object(module, attr, self.path)
            guard.start()
            self.addCleanup(guard.stop)
        db.init_db()
        self.text = pilot.batch_text()
        self.rows = [row for _, row in intake.parse_csv(self.text)]

    def preview(self, text):
        return intake.preview(intake.Intake(csv_text=text))

    def counts(self):
        with closing(db.get_conn()) as conn:
            return tuple(conn.execute("SELECT count(*), count(CASE WHEN status='published' THEN 1 END), count(CASE WHEN status='draft' THEN 1 END) FROM grants").fetchone())

    def test_clean_replay_and_backup(self):
        before = self.counts()
        a = pilot.import_pending()
        self.assertEqual(a["inserted"], 2)
        self.assertEqual(self.counts(), (before[0]+2, before[1], before[2]+2))
        with closing(sqlite3.connect(self.path.parent/"review-backups"/a["backup"])) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("SELECT count(*) FROM grants").fetchone()[0], before[0])
        self.assertEqual(pilot.import_pending()["inserted"], 0)
        self.assertEqual(self.preview(batch({**self.rows[0], "title": "Different value"}))["held"], 1)

    def test_existing_collisions_hold_whole_pilot(self):
        for category in ("medical", "food"):
            with self.subTest(category=category):
                with closing(db.get_conn()) as conn:
                    conn.execute("INSERT INTO grants(category,title,status,address,city,state,zip) VALUES(?, 'Existing', 'draft', '3419 Southwest Morgan Street', 'Seattle', 'WA', '98126-1234')", (category,))
                    conn.commit()
                self.assertEqual(self.preview(self.text)["held"], 1)
                before = self.counts()
                self.assertIsNone(pilot.import_pending())
                self.assertEqual(self.counts(), before)

    def test_within_batch_bad_zip_and_wrong_target(self):
        a = self.rows[0]
        self.assertEqual(self.preview(batch(a, {**a, "source_record_id":"different"}))["held"], 1)
        self.assertEqual(self.preview(batch({**a, "zip":"981X5"}))["held"], 1)
        with patch.object(intake, "STAGING_DB", self.path.parent/"production.db"):
            self.assertIsNone(pilot.import_pending())

    def test_city_allowlist_stays_bounded_to_reviewed_king_county_feed(self):
        a = {**self.rows[0], "city": "Kent", "zip": "98032", "address": "1 QA Fixture Road"}
        self.assertEqual(self.preview(batch(a))["new_draft"], 1)
        self.assertEqual(self.preview(batch({**a, "city": "Snohomish"}))["held"], 1)

    def test_transaction_rolls_back_on_second_insert_failure(self):
        with closing(db.get_conn()) as conn:
            conn.execute("""CREATE TRIGGER injected_failure BEFORE INSERT ON grants
                WHEN NEW.title = 'West Seattle Food Bank'
                BEGIN SELECT RAISE(ABORT, 'injected failure'); END;""")
            conn.commit()
        before = self.counts()
        with self.assertRaises(sqlite3.IntegrityError):
            pilot.import_pending()
        self.assertEqual(self.counts(), before)
        with closing(db.get_conn()) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM resource_source_records").fetchone()[0], 0)
