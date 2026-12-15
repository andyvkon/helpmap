"""Synthetic schema fixtures, not public resource records."""
import unittest

from parse_usda_snap_retail import normalize

class SnapAdapterTests(unittest.TestCase):
    def row(self, **updates):
        item = dict(State="IL", Store_Name="Test Market", Store_Street_Address="12 Example Rd",
                    City="Test City", Zip_Code="60067", Store_Type="Grocery Store",
                    Latitude="42.11", Longitude="-88.03", Record_ID="test-record-1")
        item.update(updates)
        return normalize({"attributes": item}, "2026-12-02", "2026-12-15")

    def test_staged_as_snap_shopping_not_application_office(self):
        row, error = self.row()
        self.assertFalse(error)
        self.assertEqual(row["category"], "snap")
        self.assertIn("SNAP shopping", row["title"])
        self.assertIn("Not an application office", row["description"])

    def test_reject_non_store_or_other_state(self):
        self.assertEqual(self.row(Store_Type="Restaurant Meals Program")[1], "outside_scope")
        self.assertEqual(self.row(State="OR")[1], "outside_scope")

    def test_reject_bad_location_and_identifier(self):
        self.assertEqual(self.row(Latitude="NaN")[1], "outside_state_screening_bounds")
        self.assertEqual(self.row(Longitude="120")[1], "outside_state_screening_bounds")
        self.assertEqual(self.row(Zip_Code="6006")[1], "incomplete_street_address")
        self.assertEqual(self.row(Record_ID="")[1], "missing_source_id")

if __name__=="__main__":
    unittest.main()
