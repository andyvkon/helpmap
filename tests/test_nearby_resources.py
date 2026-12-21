from app.resource_categories import LABELS
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
with patch.dict(os.environ, {"ADMIN_TOKEN": "test-only-nearby"}):
    from main import app


class NearbyResourcesTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        change = patch.object(db, "DB_PATH", Path(tmp.name) / "test.db")
        change.start()
        self.addCleanup(change.stop)
        db.init_db()
        with db.get_conn() as conn:
            conn.executemany(
                "INSERT INTO grants(title, category, status, lat, lng) VALUES(?,?,?,?,?)",
                [("Public pantry", "food", "published", 42, -88),
                 ("Other pantry", "food", "published", 42.1, -88),
                 ("Draft pantry", "food", "draft", 42, -88),
                 ("Far pantry", "food", "published", 44, -88),
                 ("Public clinic", "health clinic", "published", 42.01, -88),
                 ("Housing office", "housing", "published", 42.01, -88),
                 ("Behavioral provider", "mental-health", "published", 42.02, -88),
                 ("Near dateline", "food", "published", 52, -179.9)],
            )
        self.client = TestClient(app)

    def get(self, **overrides):
        params = {"lat": 42, "lng": -88, "radius": 10, **overrides}
        return self.client.get("/api/v2/resources/nearby", params=params)

    def test_nearest_category_count_limit_and_draft_privacy(self):
        result = self.get(category="food", limit=1).json()
        self.assertEqual(result["total"], 2)
        self.assertTrue(result["truncated"])
        self.assertEqual([r["title"] for r in result["resources"]], ["Public pantry"])
        self.assertEqual(self.get(category="medical").json()["total"], 1)
        self.assertEqual(self.get(category="shelter").json()["total"], 1)
        self.assertEqual(self.get(category="mental-health").json()["total"], 1)
        self.assertEqual(self.get(radius=3).json()["total"], 4)

    def test_multi_category_union_uses_canonical_and_legacy_without_double_counting(self):
        result = self.get(categories=["mental-health", "medical", "mental-health"]).json()
        self.assertEqual(result["total"], 2)
        self.assertEqual([r["title"] for r in result["resources"]],
                         ["Public clinic", "Behavioral provider"])
        result = self.get(categories=["food", "shelter"], limit=2).json()
        self.assertEqual(result["total"], 3)
        self.assertTrue(result["truncated"])
        self.assertEqual([r["title"] for r in result["resources"]], ["Public pantry", "Housing office"])

    def test_emergency_shelter_filter_does_not_show_housing_offices(self):
        with db.get_conn() as conn:
            conn.executemany(
                "INSERT INTO grants(title, category, status, lat, lng, state) VALUES(?,?,?,?,?,?)",
                [("Housing counseling office", "affordable-housing", "published", 42, -88, "IL"),
                 ("Public emergency intake", "emergency-shelter", "published", 42, -88, "IL"),
                 ("Rent support", "rental-assistance", "published", 42, -88, "IL"),
                 ("Unpublished housing", "affordable-housing", "draft", 42, -88, "IL")],
            )
        self.assertEqual(
            [r["title"] for r in self.get(category="emergency-shelter").json()["resources"]],
            ["Public emergency intake"],
        )
        self.assertEqual(
            [r["title"] for r in self.get(category="affordable-housing").json()["resources"]],
            ["Housing counseling office"],
        )
        self.assertEqual(
            [r["title"] for r in self.get(category="shelter").json()["resources"]],
            ["Housing counseling office", "Public emergency intake", "Rent support", "Housing office"],
        )
        self.assertEqual(self.get(category="rental-assistance").json()["total"], 1)
        self.assertEqual(self.get(categories=["shelter", "affordable-housing"]).json()["total"], 4)
        viewport = self.client.get("/api/v2/resources/viewport", params={
            "south": 41.9, "north": 42.2, "west": -88.5, "east": -87.5, "categories": ["shelter"],
        }).json()
        self.assertEqual(viewport["total"], 4)
        state = self.client.get("/api/v2/resources/state-coverage", params={"categories": ["shelter"]}).json()
        self.assertEqual(state["states"], [{"state": "IL", "count": 3}])
        self.assertEqual(self.client.get("/api/v2/resources/state-coverage", params={
            "categories": ["shelter", "rental-assistance"], "state": "IL",
        }).json()["total"], 3)

    def test_multi_category_validation(self):
        self.assertEqual(self.get(categories=["invalid"]).status_code, 422)
        self.assertEqual(self.get(categories=["food", "all"]).status_code, 422)
        self.assertEqual(self.get(categories=["substance-use"]).status_code, 200)
        self.assertEqual(self.get(category="food", categories=["medical"]).status_code, 422)
        self.assertEqual(self.get(categories=["medical"] * (len(LABELS) + 1)).status_code, 422)

    def test_viewport_only_published_bounded_and_limited(self):
        url = "/api/v2/resources/viewport"
        params = dict(south=41.9, north=42.2, west=-88.5, east=-87.5, limit=1)
        result = self.client.get(url, params={**params, "categories": ["food"]}).json()
        self.assertEqual(result["total"], 2)
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["resources"]), 1)
        all_rows = self.client.get(url, params={**params, "limit": 10}).json()
        self.assertEqual(all_rows["total"], 5)
        self.assertNotIn("Draft pantry", [r["title"] for r in all_rows["resources"]])
        self.assertEqual(self.client.get(url, params={**params, "west": -120}).status_code, 422)
        self.assertEqual(self.client.get(url, params={**params, "categories": ["invalid"]}).status_code, 422)
        across = self.client.get(url, params=dict(south=51, north=53, west=179, east=-179)).json()
        self.assertEqual(across["resources"][0]["title"], "Near dateline")

    def test_state_coverage_and_exact_state_pages(self):
        with db.get_conn() as conn:
            conn.executemany("INSERT INTO grants(title,category,status,lat,lng,state) VALUES(?,?,?,?,?,?)",[
                ("Remote clothing A","clothing","published",47.5,-122.3,"WA"),
                ("Remote clothing B","clothing","published",46.0,-117.4,"WA"),
                ("Legacy clothing","clothes","published",32,-97,"TX"),
                ("Draft clothing","clothing","draft",42,-88,"IL"),
                ("Unmapped clothing","clothing","published",None,None,"CA"),
                ("Food in WA","food","published",47,-119,"WA")])
        endpoint="/api/v2/resources/state-coverage"
        params={"categories":["clothing"]}
        counts=self.client.get(endpoint,params=params)
        self.assertEqual(counts.status_code,200,counts.text)
        self.assertEqual({row["state"]:row["count"] for row in counts.json()["states"]},{"WA":2,"TX":1})
        first=self.client.get(endpoint,params={**params,"state":"WA","limit":1}).json()
        second=self.client.get(endpoint,params={**params,"state":"WA","limit":1,"offset":1}).json()
        self.assertEqual(first["total"],2)
        self.assertEqual(second["total"],2)
        self.assertEqual([first["resources"][0]["title"],second["resources"][0]["title"]],["Remote clothing A","Remote clothing B"])
        self.assertEqual(self.client.get(endpoint,params={**params,"state":"IL"}).json()["total"],0)
        self.assertEqual(self.client.get(endpoint,params={**params,"state":"ZZ"}).status_code,422)
        self.assertEqual(self.client.get(endpoint,params={"categories":["invalid"]}).status_code,422)
        self.assertEqual(self.client.get(endpoint,params={"include_pending":"true"}).status_code,404)


    def test_area_counts_exact_independent_of_selected_category_and_page(self):
        result = self.get(category="food", limit=1).json()
        self.assertEqual(result["area_counts"]["total"], 5)
        self.assertEqual(result["area_counts"]["matched"], 2)
        self.assertEqual(result["area_counts"]["categories"]["medical"], 1)
        self.assertEqual(result["area_counts"]["categories"]["shelter"], 1)
        self.assertEqual(result["area_counts"]["categories"]["snap"], 0)
        empty = self.get(category="snap").json()
        self.assertEqual(empty["total"], 0)
        self.assertEqual(empty["area_counts"]["total"], 5)
        self.assertEqual(empty["area_counts"]["categories"]["food"], 2)
        distant = self.get(lat=30,lng=-100).json()
        self.assertEqual(distant["area_counts"]["total"],0)
        self.assertTrue(all(n==0 for n in distant["area_counts"]["categories"].values()))
        with db.get_conn() as conn:
            conn.executemany("INSERT INTO grants(title,category,status,lat,lng,state) VALUES(?,?,?,?,?,?)",[
                ("IL food","food","published",41,-89,"IL"),
                ("IL emergency shelter","emergency-shelter","published",41,-89,"IL"),
                ("IL rent help","rental-assistance","published",41,-89,"IL"),
                ("WA food","food","published",47,-119,"WA"),
                ("IL draft","food","draft",41,-89,"IL"),
                ("IL invalid","food","published",0,0,"IL")])
        result=self.client.get("/api/v2/resources/state-coverage",params={"state":"IL","categories":["food"],"limit":1}).json()
        self.assertEqual(result["total"],1)
        self.assertEqual(result["area_counts"]["total"],3)
        self.assertEqual(result["area_counts"]["categories"]["shelter"],2)
        self.assertEqual(result["area_counts"]["categories"]["food"],1)
        self.assertEqual(result["area_counts"]["categories"]["snap"],0)
        view=self.client.get("/api/v2/resources/viewport-counts",params={
            "south":40.5,"north":41.5,"west":-90,"east":-88.5,"categories":["rental-assistance"]}).json()
        self.assertEqual(view["total"],3)
        self.assertEqual(view["matched"],1)
        self.assertEqual(view["categories"]["food"],1)
        self.assertEqual(view["categories"]["shelter"],2)

    def test_dateline_and_validation(self):
        self.assertEqual(self.get(lat=52, lng=179.95).json()["resources"][0]["title"], "Near dateline")
        self.assertEqual(self.get(lat="NaN").status_code, 422)
        self.assertEqual(self.get(radius=101).status_code, 422)
        self.assertEqual(self.get(category="not-a-category").status_code, 422)


if __name__ == "__main__":
    unittest.main()

