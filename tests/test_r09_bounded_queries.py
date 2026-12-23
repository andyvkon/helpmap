"""Regression: limited metadata reads preserve scope and deterministic rank."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
os.environ.setdefault("ADMIN_TOKEN","synthetic-r09-only")
from app import db, staging_preview, staging_review_import
from main import app


class BoundedQueryRegression(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        root=Path(temp.name); path=root/"synthetic.sqlite"
        for obj,key,value in [(db,"DB_PATH",path),(staging_review_import,"STAGING_DB",path),(staging_preview,"DATA",root)]:
            p=patch.object(obj,key,value);p.start();self.addCleanup(p.stop)
        db.init_db()
        rows=[
            (1,"First public","jobs","published",42,-88,"IL"),
            (2,"Second public","jobs","published",42,-88,"IL"),
            (3,"Explicit pending","jobs","draft",42,-88,"IL"),
            (4,"Held pending","jobs","draft",42,-88,"IL"),
            (5,"Far pending","jobs","draft",32,-97,"TX"),
            (6,"Wrap east","food","draft",52,179.9,"AK"),
            (7,"Wrap west held","food","draft",52,-179.9,"AK"),
            (8,"Excluded shelter","shelter","draft",42,-88,"IL"),
            (9,"Different category","food","published",42,-88,"IL"),
            (10,"Null latitude","jobs","published",None,-88,"IL"),
        ]
        with db.get_conn() as c:
            for rid,title,category,status,lat,lng,state in rows:
                c.execute("INSERT INTO grants(id,title,summary,category,status,lat,lng,state,source_name,source_record_id,address,city,zip,source_url) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (rid,title,"Only synthetic fixture",category,status,lat,lng,state,"Synthetic",str(rid),f"{rid} Fixture St","Fixture","00000","https://example.invalid"))
                if status=="draft" and rid!=3:
                    c.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(rid,"Synthetic",str(rid),json.dumps({"preview_review":"REVIEW_ONLY_RELEASE_PENDING"})))
            fp={r["id"]:staging_preview.identity(r) for r in c.execute("SELECT * FROM grants WHERE status='draft'")}
        (root/"approved_draft_fingerprints.txt").write_text(fp[3]+"\n"+fp[4]+"\n")
        (root/"withdrawn_draft_fingerprints.txt").write_text(fp[4]+"\n"+fp[7]+"\n")
        self.client=TestClient(app);self.addCleanup(self.client.close)

    def query(self, route, **params):
        r=self.client.get("/api/v2/resources/"+route,params=params)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def test_nearby_heap_and_bound_visibility_equivalent(self):
        public=self.query("nearby",lat=42,lng=-88,radius=5,category="jobs",limit=1)
        self.assertEqual(public["total"],2)
        self.assertEqual([r["id"] for r in public["resources"]],[1])
        self.assertTrue(public["truncated"])
        result=self.query("nearby",lat=42,lng=-88,radius=5,category="jobs",limit=2,include_pending=True)
        self.assertEqual(result["total"],3)
        self.assertEqual(result["area_counts"]["total"],4)
        self.assertEqual(result["area_counts"]["matched"],3)
        self.assertEqual([r["id"] for r in result["resources"]],[1,2])
        self.assertEqual([r["summary"] for r in result["resources"]],["Only synthetic fixture"]*2)
        all_matches=self.query("nearby",lat=42,lng=-88,radius=5,category="jobs",limit=500,include_pending=True)
        self.assertEqual([r["id"] for r in all_matches["resources"]],[1,2,3])
        self.assertEqual(all_matches["resources"][2]["status"],"draft")

    def test_viewport_state_and_wrap_do_not_expose_withdrawals(self):
        box={"south":41,"north":43,"west":-89,"east":-87,"include_pending":True,"categories":["jobs"]}
        markers=self.query("viewport",**box)
        counts=self.query("viewport-counts",**box)
        self.assertEqual(markers["total"],counts["matched"])
        self.assertEqual([r["id"] for r in markers["resources"]],[1,2,3])
        state=self.query("state-coverage",state="IL",include_pending=True,categories=["jobs"])
        self.assertEqual([r["id"] for r in state["resources"]],[1,2,3])
        nation=self.query("state-coverage",include_pending=True,categories=["jobs"])
        self.assertEqual(nation["states"],[{"state":"IL","count":3},{"state":"TX","count":1}])
        wrap={"south":51,"north":53,"west":178,"east":-178,"include_pending":True}
        self.assertEqual([r["id"] for r in self.query("viewport",**wrap)["resources"]],[6])
        self.assertEqual(self.query("viewport-counts",**wrap)["matched"],1)
        result=self.query("nearby",lat=52,lng=-179.9,radius=30,include_pending=True)
        self.assertEqual([r["id"] for r in result["resources"]],[6])
