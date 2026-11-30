import unittest

from app.helpmap_ingest.core import normalize_record, validate_record


class CoordinateValidationTests(unittest.TestCase):

    def test_valid_coordinates(self):
        record = normalize_record({
            "title": "Test Resource",
            "category": "Medical",
            "source_name": "TEST",
            "source_record_id": "123",
            "lat": 41.88,
            "lng": -87.63,
        })
        self.assertEqual(validate_record(record), [])

    def test_invalid_coordinates(self):
        for field in ("lat", "lng"):
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(field=field, value=value):
                    record = normalize_record({
                        "title": "Test Resource",
                        "category": "Medical",
                        "source_name": "TEST",
                        "source_record_id": "123",
                        "lat": 41.88,
                        "lng": -87.63,
                    })
                    record[field] = value
                    self.assertIn(
                        "coordinates out of range",
                        validate_record(record),
                    )


if __name__ == "__main__":
    unittest.main()
