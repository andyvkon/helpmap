import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.stage_us_resources import normalize, normalize_public_phone, stage


def provider(**kwargs):
    row = dict(name="Program", category="medical", address="123 Main St", city="Boston", state="MA",
               zip="02121", lat="42.25", lon="-71.2", source_name="Dataset", source_id="A-12",
               source_url="https://example.org/dataset", source_updated="2026-01-01")
    row.update(kwargs)
    return row


class StagingTests(unittest.TestCase):
    def test_separates_referrals_and_bad_coordinates(self):
        self.assertEqual(normalize(provider(), "test", 2)[0]["zip"], "02121")
        self.assertEqual(normalize(provider(lat="nan"), "test", 2)[0]["review_status"], "address_review")
        self.assertEqual(normalize(provider(detail_type="Temporary"), "test", 2)[0]["review_status"], "address_review")
        self.assertEqual(normalize(provider(record_status="historical"), "test", 2)[0]["review_status"], "address_review")
        self.assertEqual(normalize(provider(address="PO Box 123"), "test", 2)[0]["review_status"], "referral_only")
        self.assertEqual(normalize(provider(status="referral_only"), "test", 2)[0]["review_status"], "referral_only")
        self.assertEqual(normalize(provider(source_url="javascript:alert(1)"), "test", 2)[1], "missing_required_identity")

    def test_contact_normalization_and_private_location_withhold(self):
        self.assertEqual(normalize_public_phone("(847) 555-1010 ext 5"), "+18475551010 x5")
        self.assertEqual(normalize_public_phone("211", allow_short_code=True), "211")
        self.assertEqual(normalize_public_phone("suspect"), "")
        self.assertEqual(normalize(provider(category="domestic-violence"), "test", 2)[1], "sensitive_location_withheld")
        self.assertEqual(normalize(provider(location_type="confidential"), "test", 2)[1], "sensitive_location_withheld")
        self.assertEqual(normalize(provider(last_checked=""), "test", 2)[0]["last_checked"], "")

    def test_hud_housing_office_is_not_a_shelter(self):
        row = provider(category="shelter", subtype="housing_counseling", source_url=(
            "https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/"
            "Single_Family_Housing_Counseling_Agencies/FeatureServer/0"
        ))
        result, error = normalize(row, "hud.csv", 2)
        self.assertIsNone(error)
        self.assertEqual(result["category"], "affordable-housing")
        self.assertEqual(result["service_name"], "housing_counseling")
        row.update(source_url="https://example.org/shelter")
        self.assertEqual(normalize(row, "shelter.csv", 3)[0]["category"], "shelter")

    def test_pin_file_is_draft_and_preserves_provenance(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            rows = [provider(), provider(), provider(source_id="b", lat="", lon="")]
            with (path / "source.csv").open("w", newline="") as file:
                csv_writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                csv_writer.writeheader()
                csv_writer.writerows(rows)
            summary = stage([path / "source.csv"], path / "out", {("dataset","A-12","medical"): "25025"})
            self.assertEqual(summary["counts"], {"map_candidate": 1, "address_review": 1})
            pin = json.loads((path / "out/map_candidates.json").read_text())[0]
            self.assertEqual(pin["status"], "draft")
            self.assertEqual(pin["county_geoid"], "25025")
            self.assertEqual(summary["approximate_county_equivalents"], 1)
            self.assertEqual(pin["_source_raw"]["source_id"], "A-12")
            self.assertNotIn("verification_date", pin)
            self.assertEqual(summary["categories"]["medical"]["map_candidate"]["by_jurisdiction"], {"MA": 1})


if __name__ == "__main__":
    unittest.main()
