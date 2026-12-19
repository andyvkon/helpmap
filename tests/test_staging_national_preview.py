import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db, staging_review_import as intake, staging_open_batch as open_batch
from app.nearby_resources import router as nearby
from app.statistics import router as stats

class NationalPreviewTests(unittest.TestCase):
    def test_open_batch_replay_and_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.db"
            with patch.object(db, "DB_PATH", path), patch.object(intake, "STAGING_DB", path):
                db.init_db()
                with db.get_conn() as conn:
                    conn.execute("INSERT INTO grants(title,category,status,lat,lng,state) VALUES('Published test','food','published',41,-88,'IL')")
                    conn.execute("INSERT INTO grants(title,category,status,lat,lng,state) VALUES('Hold test','food','draft',41,-88,'IL')")
                open_batch.import_open_batch()
                open_batch.import_open_batch()
                app = FastAPI()
                app.include_router(nearby)
                app.include_router(stats)
                client = TestClient(app)
                public = client.get("/v2/statistics").json()
                self.assertEqual(public["total_resources"], 1)
                stage = client.get("/v2/statistics?scope=staging").json()
                self.assertEqual(stage["pending_resources"], open_batch.ROWS)
                self.assertEqual(stage["states_and_dc_covered"], 51)
                self.assertEqual(stage["published_resources"], 1)
                viewport = client.get("/v2/resources/viewport?south=40&north=42&west=-89&east=-87&include_pending=true").json()
                self.assertNotIn("Hold test", [r["title"] for r in viewport["resources"]])
                self.assertTrue(any(r["status"] == "draft" for r in viewport["resources"]))
                public_view = client.get("/v2/resources/viewport?south=40&north=42&west=-89&east=-87").json()
                self.assertEqual([r["title"] for r in public_view["resources"]], ["Published test"])
                with patch.object(intake, "STAGING_DB", Path("/not/staging/data.db")):
                    self.assertEqual(client.get("/v2/statistics?scope=staging").status_code, 404)
                    self.assertEqual(client.get("/v2/resources/viewport?south=40&north=42&west=-89&east=-87&include_pending=true").status_code, 404)
                    self.assertEqual(client.get("/v2/resources/nearby?lat=41&lng=-88&include_pending=true").status_code, 404)
if __name__ == "__main__":
    unittest.main()
