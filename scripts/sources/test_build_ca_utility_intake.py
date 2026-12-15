import unittest
from build_ca_utility_intake import NOTES, location


class CaliforniaIntakeTests(unittest.TestCase):
    exact = ["id", "input", "Match", "Exact", "ADDRESS, CA, 90022", "-118.1,34.1"]
    record = {"mode":"dropbox", "address":"Public building", "unit":"", "zip":"90022"}

    def test_drop_box_has_location_but_not_walk_in_intake(self):
        self.assertEqual(location(self.record, self.exact), ("Public building", "34.1", "-118.1", ""))
        self.assertIn("Document drop box only", NOTES[self.record["mode"]])
        self.assertEqual(location(self.record, self.exact[:3] + ["Non_Exact"] + self.exact[4:]),
                         ("Public building", "", "", ""))

    def test_outage_and_paused_programs_get_no_coordinates(self):
        self.assertIsNone(location(self.record | {"mode":"paused"}, self.exact))
        self.assertEqual(location(self.record | {"mode":"outage_referral"}, self.exact),
                         ("", "", "", "referral_only"))
