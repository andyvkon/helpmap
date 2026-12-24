"""Exact opt-in cost partitions; synthetic paid/co-pay do not add evidence cohorts."""
import os
os.environ.setdefault("ADMIN_TOKEN","synthetic-test-only")
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db, staging_preview, staging_review_import
from app.nearby_resources import router
from app import service_cost as pricing

class CostPartitionTests(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name)
        originals=(db.DB_PATH,staging_review_import.STAGING_DB,staging_preview.DATA)
        self.addCleanup(self.restore,originals)
        db.DB_PATH=p/"db.sqlite"
        staging_review_import.STAGING_DB=db.DB_PATH
        staging_preview.DATA=p/"scope"
        staging_preview.DATA.mkdir()
        (staging_preview.DATA/"approved_draft_fingerprints.txt").write_text("")
        (staging_preview.DATA/"withdrawn_draft_fingerprints.txt").write_text("")
        db.init_db()
        app=FastAPI();app.include_router(router)
        self.client=TestClient(app)
        conn=db.get_conn()
        cases=[
            ("Illinois DHS SNAP application office – A","snap","IL","Illinois Department of Human Services",pricing.IL_SNAP_URL,"free1",42,-88,"published"),
            ("Illinois DHS SNAP application office – B","snap","IL","Illinois Department of Human Services",pricing.IL_SNAP_URL,"free2",42.01,-88,"published"),
            ("Unknown cost","snap","IL","Other","https://example.org","unknown1",42.02,-88,"published"),
            ("Paid synthetic","snap","IL","Synthetic","https://example.org","paid1",42.03,-88,"published"),
            ("Copay synthetic","snap","IL","Synthetic","https://example.org","copay1",42.04,-88,"published"),
            ("Legal unknown","legal","IL","Other","https://example.org","legal1",42.05,-88,"published"),
            ("Outside radius","snap","IL","Other","https://example.org","outside1",39,-89,"published"),
            ("Outside state","snap","MA","Other","https://example.org","outside2",42.1,-71.1,"published"),
            ("Outside country summary","snap","XX","Other","https://example.org","badstate",42.1,-88.1,"published"),
            ("Bad coordinates","snap","IL","Other","https://example.org","badgeo",0,0,"published"),
            ("Hidden draft","snap","IL","Other","https://example.org","draft0",42.06,-88,"draft"),
            ("Authorized draft","snap","IL","Other","https://example.org","draft1",42.07,-88,"draft"),
            ("Withdrawn draft","snap","IL","Other","https://example.org","draft2",42.08,-88,"draft"),
        ]
        for row in cases:
            rid=conn.execute("INSERT INTO grants(title,category,state,source_name,source_url,source_record_id,lat,lng,status) VALUES(?,?,?,?,?,?,?,?,?)",row).lastrowid
            if row[5] in ("draft1","draft2"):
                conn.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",
                    (rid,row[3],row[5],'{"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}'))
            if row[5]=="draft2":
                record=conn.execute("SELECT * FROM grants WHERE id=?",(rid,)).fetchone()
                (staging_preview.DATA/"withdrawn_draft_fingerprints.txt").write_text(staging_preview.identity(record)+"\n")
        conn.commit();conn.close()
        actual=pricing.service_cost
        self.real_classifier=actual
        def synthetic(category,title,state,source,url,source_id):
            return {"paid1":"paid","copay1":"copay"}.get(source_id,actual(category,title,state,source,url,source_id))
        pch=patch.object(pricing,"service_cost",synthetic)
        pch.start();self.addCleanup(pch.stop)

    def restore(self, originals):
        db.DB_PATH,staging_review_import.STAGING_DB,staging_preview.DATA=originals
    def get(self, ep, params):
        r=self.client.get("/v2/resources/"+ep,params=params)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()
    def check_counts(self,data,expected):
        counts=data["cost_counts"]
        self.assertEqual(counts,dict(zip(("all","free","paid","copay","unknown"),expected)))
        self.assertEqual(counts["all"],sum(counts[k] for k in ("free","paid","copay","unknown")))
    def test_exact_scope_price_filter_and_limits(self):
        specs=[
          ("nearby",{"lat":42,"lng":-88,"radius":15,"limit":1,"categories":"snap"},(6,2,1,1,2)),
          ("viewport",{"south":41,"north":43,"west":-89,"east":-87,"limit":1,"categories":"snap"},(6,2,1,1,2)),
          ("viewport-counts",{"south":41,"north":43,"west":-89,"east":-87,"categories":"snap"},(6,2,1,1,2)),
          ("state-coverage",{"state":"IL","limit":1,"categories":"snap"},(6,2,1,1,2)),
          ("state-coverage",{"categories":"snap"},(7,2,1,1,3)),
        ]
        for ep,p,expected in specs:
            for costs,n in [([],expected[0]),(["free"],2),(["paid"],1),(["copay"],1),(["free","copay"],3)]:
                with self.subTest(ep=ep,p=p,costs=costs):
                    base=list(p.items())+[("service_cost",x) for x in costs]
                    d=self.get(ep,base+[("include_cost_counts","true")])
                    self.check_counts(d,expected)
                    if "states" in d: self.assertEqual(sum(row["count"] for row in d["states"]),n)
                    elif ep=="viewport-counts":self.assertEqual(d["matched"],n)
                    else:self.assertEqual(d["total"],n)
                    if "resources" in d:self.assertLessEqual(len(d["resources"]),1)
                    # Default old contract returns no price breakdown.
                    baseline=self.get(ep,base)
                    self.assertNotIn("cost_counts",baseline)
    def test_staging_scope_guard_and_withdrawal(self):
        for ep,p in [
          ("nearby",{"lat":42,"lng":-88,"radius":15,"categories":"snap"}),
          ("viewport",{"south":41,"north":43,"west":-89,"east":-87,"categories":"snap"}),
          ("viewport-counts",{"south":41,"north":43,"west":-89,"east":-87,"categories":"snap"}),
          ("state-coverage",{"state":"IL","categories":"snap"})]:
            with self.subTest(ep=ep):
                d=self.get(ep,{**p,"include_cost_counts":True})
                self.check_counts(d,(6,2,1,1,2))
                d=self.get(ep,{**p,"include_cost_counts":True,"include_pending":True})
                self.check_counts(d,(7,2,1,1,3))
        staging_review_import.STAGING_DB=Path(self.tmp.name)/"not-staging.sqlite"
        r=self.client.get("/v2/resources/state-coverage",params={"include_cost_counts":True,"include_pending":True})
        self.assertEqual(r.status_code,404)
    def test_current_classifier_no_invented_paid_or_copay(self):
        with patch.object(pricing,"service_cost",self.real_classifier):
            d=self.get("state-coverage",{"state":"IL","categories":"snap","include_cost_counts":True})
            self.check_counts(d,(6,2,0,0,4))
            self.assertEqual(self.real_classifier("medical","Hospital","IL","Other","https://example.org","generic"),"unknown")
            self.assertEqual(self.real_classifier("snap","Store","IL","Illinois Department of Human Services",pricing.IL_SNAP_URL,"retail"),"unknown")
    def test_nationwide_partition_matches_authorized_state_summary(self):
        p={"categories":"snap","include_cost_counts":True}
        d=self.get("state-coverage",p)
        self.check_counts(d,(7,2,1,1,3))
        self.assertEqual(sum(r["count"] for r in d["states"]),7)
        d=self.get("state-coverage",{**p,"include_pending":True})
        self.check_counts(d,(8,2,1,1,4))
        self.assertEqual(sum(r["count"] for r in d["states"]),8)
        d=self.get("state-coverage",{**p,"include_pending":True,"service_cost":"free"})
        self.check_counts(d,(8,2,1,1,4))
        self.assertEqual(d["area_counts"]["matched"],sum(r["count"] for r in d["states"]))
