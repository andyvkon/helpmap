from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.build_private_review_inputs import build


class PrivateReviewGateTest(unittest.TestCase):
    def test_unknown_and_explicit_holds_are_not_copied(self):
        with TemporaryDirectory() as root:
            source = Path(root) / "source"
            source.mkdir()
            for name in ("food_epa.csv", "wic_new_york.csv", "unknown.csv"):
                (source / name).write_text("title\nProgram\n", encoding="utf-8")
            portable = Path(root) / "portable"
            summary = build(source, portable)
            self.assertEqual(summary["included"], ["wic_new_york.csv"])
            self.assertEqual(summary["held"][0]["rows_excluded"], 1)
            self.assertEqual(summary["unlisted"], ["unknown.csv"])
            self.assertEqual([p.name for p in portable.iterdir()], ["wic_new_york.csv"])
            with self.assertRaises(ValueError):
                build(source, portable)
