import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import collect_food_wic as d

class ImportTests(unittest.TestCase):
    def test_hawaii_typo_requires_zip_and_coordinates(self):
        self.assertEqual(d.epa_state("HA", "96701", "21.30", "-157.90"), "HI")
        self.assertEqual(d.epa_state("HA", "12345", "21.30", "-157.90"), "HA")
        self.assertEqual(d.epa_state("HA", "96701", "50", "-157.90"), "HA")

    def test_coordinate_validation(self):
        self.assertEqual(d.point(0, 0), ("", ""))
        self.assertEqual(d.point("nan", 1), ("", ""))
        self.assertEqual(d.point(40, -90), ("40.000000", "-90.000000"))

    def test_stage_preserves_referrals_and_drops_normalized_duplicates(self):
        a = dict(title="Pantry, Inc.", category="food", address="12 Main St", city="Town",
                 state="NY", zip="01234", lat="40", lng="-80", record_status="review_required")
        b = dict(a, title="pantry inc", address="12 MAIN ST")
        c = dict(a, zip="")
        r = dict(title="State office", category="wic", state="NY", record_status="referral_only")
        with tempfile.TemporaryDirectory() as tmp:
            stats = d.process("case", lambda: [a, b, c, r], Path(tmp))
            with (Path(tmp) / "case.csv").open() as stream:
                data = list(csv.DictReader(stream))
        self.assertEqual(stats["kept"], 2)
        self.assertEqual(stats["coordinates"], 1)
        self.assertEqual(stats["flags"], {"exact_normalized_duplicates": 1, "missing_required_address_or_name": 1})
        self.assertTrue(all(row["source_record_id"] for row in data))
        self.assertEqual(next(row for row in data if row["record_status"] == "referral_only")["lat"], "")

    def test_arcgis_fails_closed_on_incomplete_pagination(self):
        with patch.object(d, "read_json", side_effect=[{}, {"count": 2}, {"features": [{"attributes": {"OBJECTID": 1}}]}]):
            with self.assertRaisesRegex(ValueError, "every record exactly once"):
                d.arcgis_points("https://example.gov/layer")

    def test_usda_parser_does_not_turn_referral_into_point(self):
        p = d.StateParser()
        p.feed('<a href="/fns-contacts?f=fns_contact_state%3A264&amp;x=1">Illinois</a>')
        self.assertEqual(p.links, {"Illinois": "https://www.fna.usda.gov/fns-contacts?f=fns_contact_state%3A264&x=1"})

if __name__ == "__main__":
    unittest.main()
