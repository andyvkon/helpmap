import csv
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db, staging_review_import as intake
from app.security import ADMIN_TOKEN
from main import app


def batch(*rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=intake.FIELDS)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return f.getvalue()


class StagingReviewImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "data.db"
        self.dbpatch = patch.object(db, "DB_PATH", self.path)
        self.stagepatch = patch.object(intake, "STAGING_DB", self.path)
        self.dbpatch.start()
        self.stagepatch.start()
        self.addCleanup(self.dbpatch.stop)
        self.addCleanup(self.stagepatch.stop)
        db.init_db()
        self.client = TestClient(app)
        self.headers = {"X-Admin-Token": ADMIN_TOKEN}
        self.row = dict(source_record_id="test1", category="food", title="Test only pantry", state="IL",
                         city="Test", address="100 Test Street", zip="60000", lat="42", lng="-88",
                         source_name="test registry", source_url="https://example.org/source",
                         location_kind="public_food_distribution", preview_review=intake.PENDING)
        with db.get_conn() as c:
            c.execute("INSERT INTO grants(title, category,status,address,city) VALUES('Existing public','food','published','1 Existing','Test')")

    def post(self, action, text, digest="", headers=None):
        return self.client.post("/api/v2/staging/review-import/"+action, headers=self.headers if headers is None else headers,
                                json={"csv_text":text, "preview_digest":digest})

    def test_dry_run_apply_backup_and_replay(self):
        text=batch(self.row, self.row, {**self.row,"source_record_id":"hold","preview_review":"HOLD"})
        p=self.post("preview",text)
        self.assertEqual(p.status_code,200,p.text)
        stats=p.json()
        self.assertEqual((stats["new_draft"],stats["duplicate"],stats["held"]),(1,1,1))
        with db.get_conn() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM grants").fetchone()[0],1)
        a=self.post("apply",text,stats["preview_digest"])
        self.assertEqual(a.status_code,200,a.text)
        self.assertEqual(a.json()["inserted"],1)
        self.assertTrue((self.path.parent/"review-backups"/a.json()["backup"]).is_file())
        with db.get_conn() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM grants WHERE status='published'").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT count(*) FROM grants WHERE status='draft'").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT needs_review FROM resource_source_records").fetchone()[0],1)
        self.assertEqual(self.post("apply",text,stats["preview_digest"]).status_code,409)
        new=self.post("preview",text).json()
        self.assertEqual(new["new_draft"],0)
        self.assertEqual(self.post("apply",text,new["preview_digest"]).json()["inserted"],0)

    def test_cross_category_and_suite_collision_live_recheck(self):
        text=batch(self.row)
        planned=self.post("preview",text).json()
        self.assertEqual(planned["new_draft"],1)
        with db.get_conn() as c:
            c.execute("""INSERT INTO grants(title,category,status,address,city,state,zip)
                VALUES('Different provider','medical','draft','100 Test St Suite 10','Test','IL','60000')""")
        self.assertEqual(self.post("apply",text,planned["preview_digest"]).status_code,409)
        new=self.post("preview",text).json()
        self.assertEqual(new["held"],1)
        self.assertEqual(new["new_draft"],0)
        self.assertIn("shared building",new["outcomes"][0][2])
        self.assertEqual(self.post("apply",text,new["preview_digest"]).json()["inserted"],0)
        with db.get_conn() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM grants").fetchone()[0],2)

    def test_identical_street_and_name_in_different_states_not_false_duplicate(self):
        first={**self.row,"city":"Springfield","state":"IL","zip":"62701","lat":"39.8","lng":"-89.6"}
        second={**first,"source_record_id":"test2","state":"MA","zip":"01103","lat":"42.1","lng":"-72.6"}
        plan=self.post("preview",batch(first,second)).json()
        self.assertEqual(plan["new_draft"],2)
        self.assertEqual(plan["duplicate"],0)
        self.assertEqual(plan["held"],0)

    def test_auth_production_guard_and_shelter_hold(self):
        text=batch(self.row)
        self.assertEqual(self.post("preview",text,headers={}).status_code,401)
        with patch.object(intake,"STAGING_DB",Path("/not/staging/data.db")):
            self.assertEqual(self.post("preview",text).status_code,404)
        held=batch({**self.row,"category":"emergency-shelter","location_kind":""})
        self.assertEqual(self.post("preview",held).json()["held"],1)
        invalid=batch({**self.row,"lat":"NaN"})
        self.assertEqual(self.post("preview",invalid).json()["held"],1)


if __name__ == "__main__":
    unittest.main()

