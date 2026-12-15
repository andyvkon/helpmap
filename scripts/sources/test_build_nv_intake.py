import csv
from pathlib import Path
import tempfile
import unittest

from build_nv_intake import build, coordinates


class NevadaIntakeTests(unittest.TestCase):
    def test_exact_with_state_and_zip_only(self):
        row = ["x", "test", "Match", "Exact", "A, NV, 89121", "-115.1,36.1"]
        self.assertEqual(coordinates(row, "89121"), ("36.1", "-115.1"))
        self.assertEqual(coordinates(row, "89120"), ("", ""))
        self.assertEqual(coordinates(row[:4] + ["A, CA, 89121", row[5]], "89121"), ("", ""))

    def test_no_guessing_or_nonfinite(self):
        for row in ((), ["x", "B", "No_Match"],
                    ["x", "B", "Match", "Non_Exact", "B, NV, 89121", "-115.1,36.1"],
                    ["x", "B", "Match", "Exact", "B, NV, 89121", "inf,36.1"]):
            with self.subTest(row=row):
                self.assertEqual(coordinates(row, "89121"), ("", ""))

    def test_source_conflict_overrides_perfect_coordinates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            facts, matches, out = (root / key for key in ("facts.tsv", "census.csv", "result.csv"))
            facts.write_text(
                "id\torganization\tname\taddress\tunit\tcity\tzip\tphone\tcategory\tsource\tintake\n"
                "churchill\tA\tA\tA street\tSte 2\tFallon\t89406\t7754236695\tutility\tnorth\tcounty-intake\n")
            matches.write_text('churchill,input,Match,Exact,"A, NV, 89406","-118.6,39.4"\n')
            build(facts, matches, out, "2026-12-15")
            with out.open() as src:
                row = next(csv.DictReader(src))
            self.assertEqual(row["location_kind"], "referral_only")
            self.assertEqual((row["address"], row["lat"], row["lng"]), ("", "", ""))
            self.assertEqual(row["phone"], "7754236695")
