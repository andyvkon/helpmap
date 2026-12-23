"""Public share route tests; no live services or protected addresses."""
import os
import tempfile
import unittest
from pathlib import Path as LocalPath
from unittest.mock import patch
os.environ.setdefault("ADMIN_TOKEN","synthetic-public-resource-fixture")
from fastapi.testclient import TestClient
from app import db
from main import create_app

class PublicResourceDetailTests(unittest.TestCase):
    def setUp(self):
        root=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(db,"DB_PATH",LocalPath(root)/"fixture.db"))
        self.c=self.enterContext(TestClient(create_app()))
        fixtures=[
           (1,"Published workforce","jobs","published",42,-88,"Public fixture address"),
           (2,"Draft workforce","jobs","draft",42,-88,"PRIVATE_SYNTHETIC_DRAFT"),
           (3,"Confidential shelter","emergency-shelter","published",42,-88,"PRIVATE_SYNTHETIC_SHELTER"),
           (4,"Legacy shelter","shelter","published",42,-88,"PRIVATE_SYNTHETIC_LEGACY"),
           (5,"Confidential domestic violence","domestic-violence","published",42,-88,"PRIVATE_SYNTHETIC_DV"),
           (6,"Refugee housing","refugee","published",42,-88,"PRIVATE_SYNTHETIC_REFUGEE"),
           (7,"Unclassified","legacy medical shelter","published",42,-88,"PRIVATE_SYNTHETIC_UNKNOWN"),
           (8,"Unmapped","jobs","published",None,None,"Fixture"),
           (9,"No address","food","published",42,-88,None),
           (10,"Childcare","childcare","published",42,-88,"PRIVATE_SYNTHETIC_CHILDCARE"),
           (11,"Medical uppercase","Medical","published",42,-88,"Public clinic fixture"),
        ]
        with db.get_conn() as c:
            for rid,title,category,status,lat,lng,address in fixtures:
                c.execute("""INSERT INTO grants(id,title,category,status,lat,lng,address,city,state,zip,summary,source_name,source_url,source_record_id,phone,url)
                             VALUES(?,?,?,?,?,?,?,?,?,?,'PRIVATE_UNPROJECTED_SUMMARY','Fixture','https://example.invalid/source',?,'5551234567','https://example.invalid')""",
                          (rid,title,category,status,lat,lng,address,"Fixture","IL","60074",f"source-{rid}"))
                c.execute("""INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review)
                             VALUES(?,?,?,'PRIVATE_SYNTHETIC_RAW',1)""",(rid,"Fixture",f"source-{rid}"))
    def test_public_detail_has_bounded_projection_and_no_private_fields(self):
        r=self.c.get("/api/v2/resources/public-detail/1")
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()["id"],1)
        self.assertEqual(r.json()["status"],"published")
        self.assertEqual(set(r.json()),{"id","title","category","status","address","city","state","zip","phone","url","working_hours","source_name","source_url","source_record_id","verification_date"})
        self.assertNotIn("PRIVATE",r.text)
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(self.c.get("/api/v2/resources/public-detail/11").json()["category"],"medical")
    def test_private_unknown_and_unpublished_are_indistinguishable(self):
        for rid in range(2,11):
            r=self.c.get(f"/api/v2/resources/public-detail/{rid}?include_pending=true")
            self.assertEqual(r.status_code,404,r.text)
            self.assertEqual(r.json(),{"detail":"Public resource unavailable"})
            self.assertNotIn("PRIVATE",r.text)
        self.assertEqual(self.c.get("/api/v2/resources/public-detail/9999").status_code,404)
        self.assertEqual(self.c.get("/api/v2/resources/public-detail/0").status_code,422)
        self.assertEqual(self.c.get("/api/v2/resources/public-detail/9007199254740992").status_code,422)
        with db.get_conn() as c:c.execute("UPDATE grants SET status='draft' WHERE id=1")
        self.assertEqual(self.c.get("/api/v2/resources/public-detail/1").status_code,404)
