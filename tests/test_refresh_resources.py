import csv
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from scripts.refresh_resources import refresh

FIELDS = ["title", "category", "source_name", "source_url", "source_record_id", "lat", "lng", "retrieved"]


class RefreshResourcesTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        self.path = self.root / "source.csv"
        self.config = self.root / "config.json"
        self.stage = self.root / "stage"
        self.backups = self.root / "backups"
        self.db = self.root / "app.sqlite"
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE grants (title TEXT, status TEXT)")
            conn.execute("INSERT INTO grants VALUES ('Live record', 'published')")
        self.max_drop = 0.5
        self.write_config()

    def write_config(self, **overrides):
        adapter = dict(id="test", csv=self.path.name, min_records=1, max_drop_fraction=self.max_drop)
        adapter.update(overrides)
        if "command" in overrides:
            del adapter["csv"]
        self.config.write_text(json.dumps({"adapters": [adapter]}))

    def write_records(self, *items, retrieved="2026-01-01"):
        with self.path.open("w", newline="") as f:
            writer = csv.DictWriter(f, FIELDS)
            writer.writeheader()
            for sid, title in items:
                writer.writerow(dict(title=title, category="shelter", source_name="Agency",
                                     source_url="https://example.org/agency", source_record_id=sid,
                                     lat=41.2, lng=-87.1, retrieved=retrieved))

    def run_refresh(self, apply=False):
        return refresh(self.config, self.db, self.stage, self.backups, apply)

    def query(self, sql):
        with sqlite3.connect(self.db) as conn:
            return conn.execute(sql).fetchall()

    def test_dry_run_never_mutates_sqlite(self):
        self.write_records(("a", "First"))
        before = self.db.read_bytes()
        report = self.run_refresh()
        self.assertEqual(report["adapters"]["test"]["new"], 1)
        self.assertEqual(self.db.read_bytes(), before)
        self.assertFalse(self.backups.exists())
        diff = self.stage / report["run_id"] / "test" / "changes.jsonl"
        self.assertEqual(json.loads(diff.read_text())["after"]["title"], "First")

    def test_backup_and_delta_lifecycle_does_not_modify_grants(self):
        self.write_records(("a", "First"), ("b", "Second"))
        first = self.run_refresh(True)
        backup = Path(first["backup"])
        self.assertTrue(backup.is_file())
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        with sqlite3.connect(backup) as conn:
            self.assertEqual(conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall(),
                             [("grants",)])
        self.write_records(("a", "Edited"), ("c", "Third"), retrieved="2026-01-02")
        second = self.run_refresh(True)
        self.assertEqual(second["adapters"]["test"]["changed"], 1)
        self.assertEqual(second["adapters"]["test"]["missing"], 1)
        self.assertEqual(second["adapters"]["test"]["new"], 1)
        self.assertEqual(self.query("SELECT present FROM refresh_resources_snapshot WHERE source_record_id='b'"), [(0,)])
        self.assertEqual(self.query("SELECT * FROM grants"), [("Live record", "published")])
        self.write_records(("a", "Edited"), ("b", "Second"), ("c", "Third"), retrieved="2026-03-04")
        third = self.run_refresh()
        self.assertEqual(third["adapters"]["test"]["changed"], 0)
        self.assertEqual(third["adapters"]["test"]["reappeared"], 1)

    def test_id_churn_and_duplicate_stop_before_backup(self):
        self.write_records(("a", "First"), ("b", "Second"))
        self.run_refresh(True)
        self.write_records(("c", "Third"), ("d", "Fourth"))
        with self.assertRaisesRegex(ValueError, "unsafe ID churn"):
            self.run_refresh(True)
        self.write_records(("a", "First"), ("a", "Again"))
        with self.assertRaisesRegex(ValueError, "duplicate source_name"):
            self.run_refresh(True)
        self.assertEqual(len(list(self.backups.iterdir())), 1)

    def test_adapter_retry_then_fails_with_logs_and_no_writes(self):
        self.write_config(command=["{python}", "-c", "raise SystemExit(7)"], output="result.csv", retries=1)
        with patch("scripts.refresh_resources.time.sleep"):
            with self.assertRaisesRegex(ValueError, "attempt 2"):
                self.run_refresh(True)
        run = next(self.stage.iterdir())
        self.assertTrue((run / "test" / "attempt-1.log").is_file())
        self.assertTrue((run / "test" / "attempt-2.log").is_file())
        self.assertEqual(json.loads((run / "report.json").read_text())["state"], "failed")
        self.assertFalse(self.backups.exists())

    def test_sql_write_error_rolls_back_and_retains_backup(self):
        self.write_records(("a", "First"), ("b", "Second"))
        with patch("scripts.refresh_resources.write_changes", side_effect=sqlite3.OperationalError("simulated")):
            with self.assertRaisesRegex(sqlite3.OperationalError, "simulated"):
                self.run_refresh(True)
        self.assertEqual(self.query("SELECT name FROM sqlite_master WHERE type='table'"), [("grants",)])
        self.assertEqual(len(list(self.backups.iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
