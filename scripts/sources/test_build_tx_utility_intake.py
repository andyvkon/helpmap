import unittest
from build_tx_utility_intake import location


class TexasUtilityTests(unittest.TestCase):
    matched = ["i", "input", "Match", "Exact", "A, TX, 78617", "-97.4,30"]
    row = {"mode":"appointment", "address":"A", "unit":"Ste 1", "zip":"78617"}

    def test_exact_only(self):
        self.assertEqual(location(self.row, self.matched), ("A Ste 1", "30.0", "-97.4", ""))
        self.assertEqual(location(self.row, self.matched[:3]+["Non_Exact"]+self.matched[4:]),
                         ("A Ste 1", "", "", ""))

    def test_paused_and_referral_never_map(self):
        self.assertIsNone(location(self.row | {"mode":"paused"}, self.matched))
        self.assertEqual(location(self.row | {"mode":"official_referral"}, self.matched),
                         ("", "", "", "referral_only"))
