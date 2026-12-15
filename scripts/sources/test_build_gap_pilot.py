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

    def test_adult_learning_and_vermont_general_assistance(self):
        from collections import Counter
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        with TemporaryDirectory() as root:
            p = Path(root)
            build(fixture/"weak_state_education_rent.tsv", fixture/"weak_state_education_rent_census.csv",
                  p/"draft.csv", p/"county.csv", "2026-12-15")
            with (p/"draft.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 42)
            counts = Counter((r["state"], r["category"]) for r in rows if r["lat"])
            self.assertEqual(counts, {("DE","education"):7, ("ND","education"):8,
                                      ("HI","education"):7, ("VT","education"):5,
                                      ("WY","education"):2, ("VT","rental-assistance"):3})
            self.assertTrue(all(r["application_url"].endswith("/Incidentals")
                                for r in rows if r["category"] == "rental-assistance"))

    def test_delaware_and_vermont_delivery_keeps_failed_geocodes_off_map(self):
        from collections import Counter
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        with TemporaryDirectory() as root:
            p = Path(root)
            build(fixture/"public_rent_offices_de_vt.tsv", fixture/"public_rent_offices_de_vt_census.csv",
                  p/"draft.csv", p/"county.csv", "2026-12-15")
            with (p/"draft.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(Counter((r["state"], bool(r["lat"])) for r in rows),
                             {("DE", True): 9, ("VT", True): 6, ("VT", False): 3})
            self.assertTrue(all(not r["application_url"] for r in rows if r["state"] == "DE"))
            self.assertTrue(all(r["category"] == "rental-assistance" for r in rows))

    def test_wyoming_shelter_requires_explicit_public_intake_and_seasonal_no_pin(self):
        from collections import Counter
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        f = fixture/"wyoming_priority_s34.tsv"
        g = fixture/"wyoming_priority_s34_census.csv"
        with TemporaryDirectory() as root:
            p = Path(root)
            build(f, g, p/"draft.csv", p/"county.csv", "2026-12-15")
            with (p/"draft.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(Counter(r["category"] for r in rows if r["lat"]),
                             {"rental-assistance":2,"food":2,"education":1,"emergency-shelter":1})
            self.assertTrue(all(not r["lat"] for r in rows if r["detail_type"]=="seasonal"))
            (p/"invalid.tsv").write_text(f.read_text().replace("public_shelter_intake", "confidential"))
            with self.assertRaisesRegex(ValueError, "explicit public"):
                build(p/"invalid.tsv", g, p/"invalid.csv", p/"invalid-counties.csv", "2026-12-15")

    def test_public_meal_preserves_service_type_and_cots_is_intake(self):
        from collections import Counter
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        with TemporaryDirectory() as root:
            p=Path(root)
            build(fixture/"s35_shelter_food.tsv", fixture/"s35_shelter_food_census.csv",
                  p/"draft.csv", p/"counties.csv", "2026-12-15")
            with (p/"draft.csv").open() as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),12)
            self.assertEqual(Counter(r["category"] for r in rows if r["lat"]),
                             {"emergency-shelter":6,"food":3})
            meal=next(r for r in rows if r["source_record_id"]=="de-wilmington-sbm:food")
            self.assertEqual(meal["service_name"],"Public community meal")
            self.assertFalse(meal["lat"])
            cots=next(r for r in rows if r["source_record_id"].startswith("vt-cots"))
            self.assertIn("not a place to sleep overnight",cots["summary"])

    def test_illinois_zero_category_pilot_and_withheld_address(self):
        from collections import Counter
        from scripts.stage_us_resources import normalize
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        with TemporaryDirectory() as root:
            p=Path(root)
            build(fixture/"s36_illinois_intake.tsv", fixture/"s36_illinois_intake_census.csv",
                  p/"draft.csv", p/"counties.csv", "2026-12-15")
            with (p/"draft.csv").open() as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(Counter(r["category"] for r in rows if r["lat"]),
                             {"refugee":6,"transportation":4,"financial":3})
        row={"title":"Synthetic fixture", "category":"medical", "source_name":"Test source",
             "source_url":"https://example.com/", "address":"Anonymous", "lat":"41", "lng":"-87",
             "zip":"60601","city":"Chicago","state":"IL"}
        self.assertEqual(normalize(row,"fixture.csv",1),(None,"sensitive_location_withheld"))

    def test_workforce_cohort_has_no_tax_locations_before_season(self):
        from collections import Counter
        from app.resource_categories import LABELS
        fixture = Path(__file__).resolve().parents[2] / "documentation/data/inputs"
        with TemporaryDirectory() as root:
            p=Path(root)
            build(fixture/"s37_workforce_centers.tsv", fixture/"s37_workforce_census.csv",
                  p/"draft.csv", p/"counties.csv", "2026-12-15")
            with (p/"draft.csv").open() as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),29)
            self.assertEqual(Counter(r["state"] for r in rows if r["lat"]),
                             {"WY":14,"ND":8,"IL":3})
            self.assertTrue(all(r["category"]=="jobs" for r in rows))
        self.assertIn("tax-preparation", LABELS)
        with (fixture/"tax_2027_upcoming_review.csv").open() as stream:
            upcoming=list(csv.DictReader(stream))
        self.assertEqual(len(upcoming),5)
        self.assertTrue(all(r["service_starts"]>"2026-12-15" and
                            r["review_status"]=="upcoming_review_not_open" for r in upcoming))
