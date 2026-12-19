import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db

with patch.dict(os.environ, {"ADMIN_TOKEN": "test-only-statistics"}):
    from main import app


class StatisticsTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for change in (
            patch.object(db, "DB_PATH", Path(tmp.name) / "test.db"),
            patch("app.security.ADMIN_TOKEN", "test-only-statistics"),
        ):
            change.start()
            self.addCleanup(change.stop)
        db.init_db()
        with db.get_conn() as conn:
            conn.executemany(
                """INSERT INTO grants(title,category,status,state,city,address,lat,lng,source_name,verification_date)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                [("Published site", "food", "published", "IL", "Palatine", "Example address", 42, -88, "Example", "2026-01-01"),
                 ("Draft site", "wic", "draft", "NY", "NYC", "Never include raw street", 41, -73, "Other", "")],
            )
        self.client = TestClient(app)

    def test_public_scope_counts_and_never_exposes_addresses(self):
        result = self.client.get("/api/v2/statistics")
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertEqual(data["total_resources"], 1)
        self.assertEqual(data["states_and_dc_covered"], 1)
        self.assertEqual(data["verification_dates_recorded"], 1)
        self.assertIsNone(data["records_requiring_review"])
        self.assertIsNone(data["unique_organizations"])
        self.assertIsNone(data["counties_covered"])
        self.assertNotIn("Example address", result.text)
        self.assertNotIn("Draft site", result.text)
        self.assertEqual(self.client.get("/statistics").status_code, 200)

    def test_mapped_breakdowns_distinguish_unmapped_and_drafts(self):
        with db.get_conn() as conn:
            conn.execute("""INSERT INTO grants(title,category,status,state,city,lat,lng)
                          VALUES('Unmapped site','food','published','CA','Los Angeles',NULL,NULL)""")
        public = self.client.get("/api/v2/statistics").json()
        self.assertEqual(public["total_resources"], 2)
        self.assertEqual(public["mapped_resources"], 1)
        self.assertEqual(dict((item["label"], item["count"]) for item in public["breakdown"]["category"]), {"food": 2})
        self.assertEqual(dict((item["label"], item["count"]) for item in public["mapped_breakdown"]["category"]), {"food": 1})
        self.assertEqual(dict((item["label"], item["count"]) for item in public["mapped_breakdown"]["state"]), {"CA": 0, "IL": 1})
        review = self.client.get("/api/v2/statistics?scope=review",
            headers={"X-Admin-Token": "test-only-statistics"}).json()
        self.assertEqual(dict((item["label"], item["count"]) for item in review["mapped_breakdown"]["category"]), {"food": 1, "wic": 1})
 
    def test_derived_counties_are_scoped_to_record_visibility(self):
        with db.get_conn() as conn:
            conn.execute("UPDATE grants SET county_geoid = '17031' WHERE status='published'")
            conn.execute("UPDATE grants SET county_geoid = '36061' WHERE status='draft'")
        self.assertEqual(self.client.get("/api/v2/statistics").json()["counties_covered"], 1)
        self.assertEqual(self.client.get("/api/v2/statistics?scope=review",
            headers={"X-Admin-Token": "test-only-statistics"}).json()["counties_covered"], 2)

    def test_review_scope_requires_admin_and_exposes_only_aggregate(self):
        self.assertEqual(self.client.get("/api/v2/statistics?scope=review").status_code, 401)
        result = self.client.get("/api/v2/statistics?scope=review", headers={"X-Admin-Token": "test-only-statistics"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["total_resources"], 2)
        self.assertEqual(result.json()["records_requiring_review"], 1)
        self.assertNotIn("Never include raw street", result.text)
        self.assertEqual(self.client.get("/api/v2/statistics?scope=invalid").status_code, 422)


if __name__ == "__main__":
    unittest.main()
