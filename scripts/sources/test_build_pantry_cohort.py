import csv
from pathlib import Path
import tempfile
import unittest

from scripts.sources.build_pantry_cohort import build, point


class PantryCohortTest(unittest.TestCase):
    def test_state_county_zip_exact_required(self):
        row = dict(address="4001 Speedway", city="Austin", zip="78751", state="TX", county="48453")
        match = ["x", "", "Match", "Exact", "4001 SPEEDWAY, AUSTIN, TX, 78751", "-97.73,30.30",
                 "", "", "48", "453"]
        self.assertEqual(point(row, match), ("30.3", "-97.73"))
        for field, wrong in [(3,"Non_Exact"), (4,"4001 SPEEDWAY, AUSTIN, TX, 78705"), (8,"06"), (9,"113"), (5,"0,0")]:
            changed = match.copy()
            changed[field] = wrong
            self.assertEqual(point(row, changed), ("", ""))

    def test_real_snapshot_preserves_address_conflict_as_referral(self):
        fixtures = Path(__file__).resolve().parents[2] / "documentation" / "data" / "inputs"
        with tempfile.TemporaryDirectory() as scratch:
            output = Path(scratch) / "new.csv"
            result = build(fixtures/"tx_food_operator_facts.tsv", fixtures/"tx_food_census_response.csv", output, "2026-12-15")
            with output.open(newline="",encoding="utf-8") as f:
                rows = {r["source_record_id"]:r for r in csv.DictReader(f)}
        self.assertEqual(dict(result), {"candidate":3,"referral":1})
        self.assertEqual(rows["white-rock"]["location_kind"], "referral_only")
        self.assertFalse(rows["white-rock"]["address"] or rows["white-rock"]["lat"])
