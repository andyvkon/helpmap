import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.sources.build_gap_pilot import build, LOCAL_BOUNDS
from scripts.sources.build_pantry_cohort import BOUNDS


class GapPilotTest(unittest.TestCase):
    def test_checked_food_and_rent_rows_preserve_service_and_hold_unmatched(self):
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        with TemporaryDirectory() as root:
            p = Path(root)
            build(fixture/"de_wy_gap_facts.tsv", fixture/"de_wy_gap_census.csv", p/"draft.csv", p/"county.csv", "2026-12-15")
            with (p/"draft.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 11)
            self.assertEqual(len({r["source_record_id"] for r in rows}), 11)
            self.assertEqual(sum(bool(r["lat"]) for r in rows), 8)
            self.assertEqual(sum(r["category"]=="rental-assistance" and bool(r["lat"]) for r in rows), 4)
            self.assertFalse(next(r for r in rows if r["state"]=="WY")["lat"])
            self.assertIn("stairs", next(r for r in rows if r["state"]=="IL")["eligibility"])
            self.assertIn("DE",LOCAL_BOUNDS)
            self.assertNotIn("DE",BOUNDS)

    def test_sms_only_office_has_no_callable_number(self):
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        with TemporaryDirectory() as root:
            p = Path(root)
            build(fixture/"weak_state_food_dental.tsv", fixture/"weak_state_food_dental_census.csv", p/"draft.csv", p/"county.csv", "2026-12-15")
            with (p/"draft.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 16)
            finley=next(r for r in rows if r["source_record_id"].startswith("nd-finley:"))
            self.assertEqual(finley["phone"], "")
            self.assertIn("SMS only", finley["summary"])
