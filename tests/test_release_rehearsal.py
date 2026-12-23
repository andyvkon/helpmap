import csv
from datetime import timedelta
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from scripts import release_preflight as preflight
from scripts import release_rehearsal as rehearsal
from test_release_gate import DAY, candidate, source_for, review_for


class RehearsalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.snapshot = self.root / "offline.sqlite"
        self.batch = self.root / "staging.csv"
        self.sources = self.root / "sources.json"
        self.reviews = self.root / "reviews.json"
        self.manifest = self.root / "manifest.json"
        with sqlite3.connect(self.snapshot) as db:
            columns = ",".join(f"{k} {'REAL' if k in ('lat','lng') else 'TEXT'}" for k in rehearsal.FIELDS)
            db.execute(f"CREATE TABLE grants(id INTEGER PRIMARY KEY,status TEXT,{columns})")
        self.row = candidate(record_status="published")
        self.write_reviewed(self.row)

    def write_reviewed(self, row):
        with self.batch.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(row))
            w.writeheader()
            w.writerow(row)
        self.sources.write_text(json.dumps([source_for(row)]))
        self.reviews.write_text(json.dumps([review_for(row)]))
        self.manifest.write_text(json.dumps(preflight.build([self.batch], self.sources, self.reviews, DAY)))

    def run_rehearsal(self, day=DAY):
        return rehearsal.rehearse(self.snapshot, self.manifest, [self.batch], self.sources, self.reviews, day)

    def test_insert_replay_restore_and_input_unchanged(self):
        digest = preflight.sha256(self.snapshot)
        result = self.run_rehearsal()
        self.assertEqual((result["before"], result["would_insert_in_copy"], result["after"]), (0, 1, 1))
        self.assertEqual((result["replay_inserts"], result["rollback_count"], result["published"]), (0, 0, 0))
        self.assertTrue(result["backup_and_restore_verified"])
        self.assertEqual(preflight.sha256(self.snapshot), digest)

    def test_pending_even_with_preflight_success_refused(self):
        self.write_reviewed(dict(self.row, record_status="pending_review"))
        with self.assertRaisesRegex(ValueError, "pending rows blocked"):
            self.run_rehearsal()

    def test_changed_and_aged_inputs_refused(self):
        with self.assertRaisesRegex(ValueError, "current UTC"):
            self.run_rehearsal(DAY + timedelta(days=1))
        self.batch.write_text(self.batch.read_text().replace(self.row["title"], "Changed"))
        with self.assertRaises(ValueError):
            self.run_rehearsal()

    def test_unapproved_refused(self):
        self.reviews.write_text("[]")
        with self.assertRaisesRegex(ValueError, "record_not_approved"):
            self.run_rehearsal()

    def test_conflict_leaves_target_untouched(self):
        with sqlite3.connect(self.snapshot) as db:
            db.execute("INSERT INTO grants(status,source_name,source_record_id) VALUES ('draft',?,?)",
                       (self.row["source_name"], self.row["source_record_id"]))
        original = preflight.sha256(self.snapshot)
        with self.assertRaisesRegex(ValueError, "conflicting destination"):
            self.run_rehearsal()
        self.assertEqual(preflight.sha256(self.snapshot), original)

    def test_copy_transaction_rolls_back_earlier_insert(self):
        with sqlite3.connect(self.snapshot) as db:
            other = dict(self.row, source_record_id="another")
            with self.assertRaisesRegex(ValueError, "possible duplicate"):
                rehearsal.apply(db, [self.row, other])
            self.assertEqual(rehearsal.count(db), 0)


if __name__ == "__main__":
    unittest.main()
