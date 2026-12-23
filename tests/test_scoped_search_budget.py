"""Regression gate: scoped draft searches must not repeatedly hash unrelated states."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import db, staging_preview, staging_review_import as intake
from app.nearby_resources import router

class ScopedSearchBudgetTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        directory = Path(self.folder.name)
        path = directory / "data.db"
        for obj, field, value in (
            (db, "DB_PATH", path), (intake, "STAGING_DB", path),
            (staging_preview, "DATA", directory),
        ):
            change = patch.object(obj, field, value)
            change.start()
            self.addCleanup(change.stop)
        db.init_db()
        with db.get_conn() as conn:
            conn.executemany(
                "INSERT INTO grants(title,category,status,lat,lng,state,source_record_id) "
                "VALUES(?,?,?,?,?,?,?)",
                [
                    ("AL public", "food", "published", 32.7, -86.8, "AL", "public"),
                    ("AL approved", "food", "draft", 32.7, -86.8, "AL", "approved"),
                    ("AL withdrawn", "food", "draft", 32.7, -86.8, "AL", "withdrawn"),
                    ("AL private", "food", "draft", 32.7, -86.8, "AL", "private"),
                ] + [
                    (f"Remote {i}", "food", "draft", 47.6, -122.3, "WA", f"remote-{i}")
                    for i in range(256)
                ],
            )
            rows = conn.execute("SELECT * FROM grants WHERE status='draft'").fetchall()
        approved = [staging_preview.identity(r) for r in rows if r["title"] != "AL private"]
        withdrawn = [staging_preview.identity(r) for r in rows if r["title"] == "AL withdrawn"]
        (directory / "approved_draft_fingerprints.txt").write_text("\n".join(approved) + "\n")
        (directory / "withdrawn_draft_fingerprints.txt").write_text("\n".join(withdrawn) + "\n")
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def request(self, path):
        response = self.client.get("/v2/resources/" + path)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_state_city_radius_viewport_and_counts_exclude_unrelated_resources(self):
        for path in (
            "state-coverage?state=AL&limit=1&offset=0",
            "nearby?lat=32.7&lng=-86.8&radius=10&limit=20",
            "viewport?south=32&north=33&west=-87&east=-86",
        ):
            with self.subTest(path=path):
                data = self.request(path + "&include_pending=true")
                self.assertTrue(data["resources"])
                self.assertTrue(all(r["state"] == "AL" for r in data["resources"]))
                self.assertTrue({r["title"] for r in data["resources"]} <= {"AL public", "AL approved"})
        page = self.request("state-coverage?state=AL&limit=1&offset=1&include_pending=true")
        self.assertEqual(page["total"], 2)
        self.assertEqual(page["area_counts"]["total"], 2)
        self.assertEqual([r["title"] for r in page["resources"]], ["AL approved"])
        empty = self.request("state-coverage?state=DC&include_pending=true")
        self.assertEqual(empty["total"], 0)
        self.assertEqual(empty["resources"], [])
        public = self.request("state-coverage?state=AL")
        self.assertEqual([r["title"] for r in public["resources"]], ["AL public"])

    def test_warm_scoped_requests_do_not_rehash_unrelated_drafts(self):
        # Permit initial construction of a safe revision-keyed index, but not
        # rebuilding it for every scoped lookup. Count work rather than timing
        # on a potentially noisy shared CI runner.
        self.request("state-coverage?state=AL&include_pending=true")
        for path in (
            "state-coverage?state=AL&categories=food&include_pending=true",
            "state-coverage?state=AL&limit=1&offset=1&include_pending=true",
            "state-coverage?state=DC&include_pending=true",
            "nearby?lat=32.7&lng=-86.8&radius=10&include_pending=true",
            "viewport?south=32&north=33&west=-87&east=-86&include_pending=true",
            "viewport-counts?south=32&north=33&west=-87&east=-86&include_pending=true",
        ):
            with self.subTest(path=path):
                with patch.object(staging_preview, "identity", wraps=staging_preview.identity) as spy:
                    self.request(path)
                unrelated = sum(call.args[0]["state"] == "WA" for call in spy.call_args_list)
                self.assertEqual(unrelated, 0, f"Unrelated draft fingerprints recomputed: {unrelated}")

if __name__ == "__main__":
    unittest.main()
