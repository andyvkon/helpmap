"""Staging-only opt-in matrix, exact visible mapped counts; synthetic data only."""
import os
os.environ.setdefault("ADMIN_TOKEN","synthetic-test-only")
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db, staging_preview, staging_review_import
from app.statistics import router

class StateCategoryTests(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name)
        original=(db.DB_PATH, staging_review_import.STAGING_DB, staging_preview.DATA)
        self.addCleanup(self.restore, original)
        db.DB_PATH=p/"db.sqlite"; staging_review_import.STAGING_DB=db.DB_PATH
        staging_preview.DATA=p/"scope"; staging_preview.DATA.mkdir()
        (staging_preview.DATA/"approved_draft_fingerprints.txt").write_text("")
        (staging_preview.DATA/"withdrawn_draft_fingerprints.txt").write_text("")
        db.init_db()
        app=FastAPI(); app.include_router(router); self.client=TestClient(app)
        with db.get_conn() as conn:
            cases=[
                ("Snap 1","snap"," IL ",42,-88,"published",None),
                ("Jobs"," Jobs ","IL",42,-88,"published",None),
                ("Food","food","CA",38,-122,"published",None),
                ("Unmapped","food","CA",0,0,"published",None),
                ("Foreign state","food","XX",40,-88,"published",None),
                ("Malformed state","food","IL:bad",40,-88,"published",None),
                ("Unclassified"," ","IL",42,-88,"published",None),
                ("Authorized","food","CA",38,-122,"draft","ledger"),
                ("Unauthorized","food","CA",38,-122,"draft",None),
                ("Withdrawn","food","CA",38,-122,"draft","withdrawn"),
                ("Sensitive","domestic-violence","CA",38,-122,"draft","ledger"),
            ]
            for i,(title,cat,state,lat,lng,status,ledger) in enumerate(cases,1):
                rid=conn.execute("INSERT INTO grants(title,category,state,lat,lng,status,source_name,source_record_id) VALUES(?,?,?,?,?,?,?,?)",(title,cat,state,lat,lng,status,"Fixture",str(i))).lastrowid
                if ledger:
                    conn.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",(rid,"Fixture",str(i),'{"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}'))
                if ledger == "withdrawn":
                    record=conn.execute("SELECT * FROM grants WHERE id=?",(rid,)).fetchone()
                    (staging_preview.DATA/"withdrawn_draft_fingerprints.txt").write_text(staging_preview.identity(record)+"\n")
            conn.commit()
    def restore(self, original):
        db.DB_PATH,staging_review_import.STAGING_DB,staging_preview.DATA=original
    def request(self, params):
        return self.client.get("/v2/statistics",params=params)
    def test_opt_in_scope_exact_and_no_default_change(self):
        base=self.request({"scope":"staging"}); self.assertEqual(base.status_code,200,base.text)
        obj=base.json()
        self.assertNotIn("mapped_state_category",obj)
        r=self.request({"scope":"staging","include_state_category":True});self.assertEqual(r.status_code,200,r.text)
        data=r.json(); matrix=data.pop("mapped_state_category")
        self.assertEqual(data,obj)
        self.assertEqual(matrix,{"cells":[{"state":"CA","category":"food","count":2},{"state":"IL","category":"jobs","count":1},{"state":"IL","category":"snap","count":1}],"mapped_in_matrix":4,"mapped_without_known_state_or_category":3})
        self.assertEqual(matrix["mapped_in_matrix"]+matrix["mapped_without_known_state_or_category"],obj["mapped_resources"])
        self.assertNotIn("title",str(matrix));self.assertNotIn("Withdrawn",str(matrix))
    def test_public_and_review_opt_in_rejected(self):
        for scope in ("public","review"):
            self.assertEqual(self.request({"scope":scope,"include_state_category":True}).status_code,422)
        self.assertEqual(self.request({"scope":"public"}).status_code,200)
    def test_production_scope_guard(self):
        staging_review_import.STAGING_DB=Path(self.tmp.name)/"other.sqlite"
        self.assertEqual(self.request({"scope":"staging","include_state_category":True}).status_code,404)
