import unittest

from parse_hud_housing import normalize

class HudHousingTests(unittest.TestCase):
    def parse(self, address, geom=None):
        record = dict(OBJECTID=1, AGC_HCS_ID="42", AGC_NAME="Example",
                      AGC_ADDRESS=address, AGC_CITY="Boston", AGC_STATE="MA",
                      AGC_ZIP_CODE="02111-1234", AGC_PHONE_NBR="617 555 0100")
        return normalize("hca", record, geom if geom is not None else dict(x=-71.1,y=42.3),
                         "https://example.org", "HUD", "housing_counseling", "2026-01-01", "2026-12-15")

    def test_keeps_qualified_location_candidate(self):
        why, row = self.parse("1 Example Street")
        self.assertEqual(why, "")
        self.assertEqual(row["zip"], "02111")
        self.assertEqual(row["phone"], "617-555-0100")
        self.assertEqual(row["category"], "affordable-housing")
        self.assertIn("Not an emergency shelter.", row["description"])
        self.assertEqual(row["verification_status"], "official_source_needs_provider_confirmation")

    def test_excludes_po_boxes(self):
        self.assertIsNone(self.parse("P.O. BOX 55")[1])
        self.assertIsNone(self.parse("POST OFFICE BOX 55")[1])
        self.assertIsNone(self.parse("PO BOX 55")[1])

    def test_excludes_missing_or_wrong_geocoder(self):
        self.assertIsNone(self.parse("1 Example Street", {})[1])
        self.assertIsNone(self.parse("1 Example Street", {"x": 0,"y": 0})[1])

if __name__ == "__main__":
    unittest.main()
