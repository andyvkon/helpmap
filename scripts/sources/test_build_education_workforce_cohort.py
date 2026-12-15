import csv
from pathlib import Path
import tempfile
import unittest

from scripts.sources.build_education_workforce_cohort import build

class IntakeCohortTest(unittest.TestCase):
    def test_actual_sources_stay_in_correct_categories_and_unmatched_are_not_pinned(self):
        f=Path(__file__).resolve().parents[2]/"documentation"/"data"/"inputs"
        with tempfile.TemporaryDirectory() as root:
            d=Path(root)
            counts=build(f/"education_workforce_operator_facts.tsv",f/"education_workforce_census.csv",d/"output.csv",d/"counties.csv","2026-12-15")
            self.assertEqual(counts,{"education_points":9,"education_address_review":1,"jobs_points":2,"jobs_address_review":2})
            with (d/"output.csv").open(newline="",encoding="utf-8") as source:
                rows=list(csv.DictReader(source))
            self.assertEqual({r["category"] for r in rows if r["state"]=="IL"},{"education"})
            self.assertEqual({r["category"] for r in rows if r["state"]=="TX"},{"jobs"})
            self.assertEqual({r["source_record_id"] for r in rows if not r["lat"]},{"dawson","alamo-nw","alamo-foodbank"})
            self.assertFalse(any(r["source_status"]=="verified" for r in rows))

    def test_wic_enrollment_points_do_not_pin_non_exact_addresses(self):
        f = Path(__file__).resolve().parents[2] / "documentation" / "data" / "inputs"
        with tempfile.TemporaryDirectory() as root:
            d=Path(root)
            counts=build(f/"tx_wic_intake_facts.tsv", f/"tx_wic_census.csv", d/"out.csv", d/"counties.csv", "2026-12-15")
            self.assertEqual(counts, {"wic_points": 13, "wic_address_review": 8})
            with (d/"out.csv").open(newline="", encoding="utf-8") as stream:
                rows={r["source_record_id"]: r for r in csv.DictReader(stream)}
            self.assertEqual({row["service_name"] for row in rows.values()}, {"WIC enrollment clinic"})
            self.assertFalse(rows["far-south"]["lat"])  # Census returned East while the operator says West.
            self.assertIn("scheduling line", rows["st-john"]["summary"])
            self.assertNotIn("rosewood", rows)  # Recurring mobile stop excluded from the fixed-site cohort.

    def test_disability_district_offices_are_application_assistance_not_general_jobs(self):
        f = Path(__file__).resolve().parents[2] / "documentation" / "data" / "inputs"
        with tempfile.TemporaryDirectory() as root:
            d = Path(root)
            counts=build(f/"nv_disability_intake_facts.tsv", f/"nv_disability_census.csv", d/"out.csv", d/"county.csv", "2026-12-15")
            self.assertEqual(counts, {"disability_points": 2})
            with (d/"out.csv").open(newline="", encoding="utf-8") as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual({row["category"] for row in rows}, {"disability"})
            self.assertEqual({row["application_url"] for row in rows}, {"https://vrnevada.nv.gov/applications/"})
            self.assertTrue(all("does not guarantee" in row["eligibility"] for row in rows))

    def test_texas_disability_does_not_inherit_nevada_application(self):
        f = Path(__file__).resolve().parents[2] / "documentation" / "data" / "inputs"
        with tempfile.TemporaryDirectory() as root:
            d=Path(root)
            self.assertEqual(build(f/"tx_vr_intake_facts.tsv", f/"tx_vr_census.csv", d/"out.csv", d/"county.csv", "2026-12-15"),
                             {"disability_points": 6, "disability_address_review": 3})
            with (d/"out.csv").open(newline="", encoding="utf-8") as stream:
                rows=list(csv.DictReader(stream))
            self.assertTrue(all("workforcesolutionsalamo.org" in x["application_url"] and "Texas" in x["eligibility"] for x in rows))
            self.assertFalse(next(s for s in rows if s["source_record_id"].endswith("new-braunfels"))["lat"])
