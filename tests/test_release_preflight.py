import csv
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import release_preflight as preflight
from test_release_gate import DAY, candidate, source_for, review_for


class ReleasePreflightTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.batch = self.root / "synthetic.csv"
        self.sources = self.root / "source_decisions.json"
        self.reviews = self.root / "record_decisions.json"
        self.manifest = self.root / "manifest.json"
        self.row = candidate()
        self.write_batch(self.row)
        self.sources.write_text(json.dumps([source_for(self.row)]))
        self.reviews.write_text(json.dumps([review_for(self.row)]))

    def write_batch(self, *rows):
        with self.batch.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=self.row.keys())
            writer.writeheader()
            writer.writerows(rows)

    def build(self):
        return preflight.build([self.batch], self.sources, self.reviews, DAY)

    def check(self, day=DAY):
        return preflight.verify(self.manifest, [self.batch], self.sources, self.reviews, day)

    def save(self):
        data = self.build()
        self.manifest.write_text(json.dumps(data))
        return data

    def test_build_matches_verify_without_output_writes_or_row_values(self):
        original = {p: p.read_bytes() for p in self.root.iterdir()}
        data = self.build()
        self.assertEqual(original, {p: p.read_bytes() for p in self.root.iterdir()})
        self.assertEqual(data["eligible_count"], 1)
        self.assertIs(data["production_approval"], False)
        self.assertEqual(data["published"], 0)
        for key in ["address", "source_url", "title"]:
            self.assertNotIn(self.row[key], json.dumps(data))
        self.assertEqual(self.save(), self.check())

    def test_missing_approval_partial_batch_or_empty_batch_refused(self):
        self.reviews.write_text("[]")
        with self.assertRaisesRegex(ValueError, "record_not_approved"):
            self.build()
        self.reviews.write_text(json.dumps([review_for(self.row)]))
        self.write_batch(self.row, candidate(source_record_id="other"))
        with self.assertRaisesRegex(ValueError, "record_not_approved"):
            self.build()
        self.write_batch()
        with self.assertRaisesRegex(ValueError, "batch must contain"):
            self.build()

    def test_reserialized_decisions_are_not_the_same_reviewed_artifact(self):
        self.save()
        self.sources.write_text(self.sources.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            self.check()

    def test_changed_csv_invalidates_even_ignored_line_number(self):
        self.save()
        self.write_batch(candidate(input_row="999"))
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            self.check()

    def test_expired_manifest_and_self_declared_production_approval_refused(self):
        saved = self.save()
        with self.assertRaisesRegex(ValueError, "current UTC day"):
            self.check(DAY + timedelta(days=1))
        saved["production_approval"] = True
        self.manifest.write_text(json.dumps(saved))
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            self.check()

    def test_unused_approvals_and_duplicate_input_refused(self):
        self.reviews.write_text(json.dumps([review_for(self.row), review_for(candidate(source_record_id="unused"))]))
        with self.assertRaisesRegex(ValueError, "unused decisions"):
            self.build()
        with self.assertRaisesRegex(ValueError, "distinct input files"):
            preflight.build([self.batch, self.batch], self.sources, self.reviews, DAY)

    def test_changes_detected_during_gate_evaluation(self):
        actual = preflight.gate.audit
        def mutate(*args, **kwargs):
            result = actual(*args, **kwargs)
            self.sources.write_text(self.sources.read_text() + "\n")
            return result
        with patch.object(preflight.gate, "audit", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "bytes changed"):
                self.build()

    def test_batch_ceiling_is_enforced(self):
        with patch.object(preflight, "MAX_ROWS", 0):
            with self.assertRaisesRegex(ValueError, "batch must contain"):
                self.build()
