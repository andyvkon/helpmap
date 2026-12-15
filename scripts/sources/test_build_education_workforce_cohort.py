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
