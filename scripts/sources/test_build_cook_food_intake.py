import csv
from pathlib import Path
import tempfile
import unittest

from scripts.sources.build_cook_food_intake import build, exact_point

ROW = {"address":"1 Illinois Blvd", "city":"Hoffman Estates", "zip":"60169"}
MATCH = ["x","","Match","Exact","1 ILLINOIS BLVD, HOFFMAN ESTATES, IL, 60169",
         "-88.09,42.02","","","17","031"]


class CookFoodIntakeTest(unittest.TestCase):
    def test_only_exact_street_zip_and_county(self):
        self.assertEqual(exact_point(ROW, MATCH), ("42.02", "-88.09"))
        for column, replacement in [(3, "Non_Exact"), (9, "043"),
                                    (4, "2 ILLINOIS BLVD, HOFFMAN ESTATES, IL, 60169"),
                                    (5, "nan,42.02")]:
            wrong = list(MATCH)
            wrong[column] = replacement
            self.assertEqual(exact_point(ROW, wrong), ("", ""))
        self.assertEqual(exact_point(ROW, ["x","","No_Match"]), ("", ""))

    def test_real_source_cohort_keeps_maine_off_map_and_palatine_deduped(self):
        repo = Path(__file__).resolve().parents[2] / "documentation" / "data" / "inputs"
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "new.csv"
            build(repo/"cook_food_provider_facts.tsv", repo/"cook_food_census_response.csv", out, "2026-12-15")
            with out.open(newline="",encoding="utf-8") as stream:
                rows = {r["source_record_id"]: r for r in csv.DictReader(stream)}
        self.assertEqual(len(rows), 7)
        self.assertNotIn("palatine", rows)
        self.assertEqual([key for key, r in rows.items() if not r["lat"]], ["maine"])
        self.assertIn("appointment", rows["elk-grove"]["summary"].lower())
        self.assertIn("different geographic descriptions", rows["faith-feeds"]["eligibility"])
