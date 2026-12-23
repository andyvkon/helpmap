"""Local synthetic anonymous outcome reports; never real beneficiaries."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("ADMIN_TOKEN","isolated-ci-test-key")
from fastapi.testclient import TestClient
from app import db,outcome_reports as outcomes
from app.security import ADMIN_TOKEN
from main import create_app

ORIGIN={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
MOD="moderation_fixture_only_"+"M"*32
CONTROL="control_fixture_only_"+"C"*32
ADMIN={**ORIGIN,"X-Admin-Token":ADMIN_TOKEN}
SCOPE={**ORIGIN,"X-HelpMap-Scoped-Token":MOD}

class OutcomeReportsTest(unittest.TestCase):
    def setUp(self):
        self.temp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(db,"DB_PATH",Path(self.temp)/"fixture.db"))
        self.enterContext(patch.dict(os.environ,{"HELPMAP_REVIEW_MODERATOR_TOKEN":MOD,"HELPMAP_CONTROL_CENTER_TOKEN":CONTROL,"HELPMAP_REVIEW_QUARANTINE_DIR":"","HELPMAP_ANALYTICS_DB":""}))
        self.c=self.enterContext(TestClient(create_app()))
    def payload(self,**kw):return {"submission_id":str(uuid4()),"consent":True,"found_training":True,**kw}
    def submit(self,p=None,headers=ORIGIN):return self.c.post("/api/v2/outcomes",json=p or self.payload(),headers=headers)
    def summary(self):return self.c.get("/api/v2/outcomes/summary").json()
    def queue(self,state="pending",headers=SCOPE):return self.c.get("/api/v2/admin/outcomes",headers=headers,params={"state":state})
    def decide(self,i,state="approved",headers=SCOPE):return self.c.patch(f"/api/v2/admin/outcomes/{i}",headers=headers,json={"state":state})
    def add_approved(self,**kw):
        r=self.submit(self.payload(**kw));self.assertEqual(r.status_code,201,r.text)
        i=self.queue().json()["items"][0]["id"];self.assertEqual(self.decide(i).status_code,200);return i

    def test_empty_pending_moderation_and_threshold_bands(self):
        self.assertEqual(self.summary()["state"],"no_approved_reports")
        p=self.payload(received_help=True,reported_employment=False)
        self.assertEqual(self.submit(p).status_code,201)
        self.assertEqual(self.summary()["state"],"no_approved_reports")
        row=self.queue().json()["items"][0]
        self.assertNotIn("submission_id",row);self.assertNotIn("name",row)
        self.assertEqual(self.decide(row["id"]).status_code,200)
        self.assertEqual(self.summary()["counts"],{"received_help":None,"found_training":None,"reported_employment":None})
        ids=[self.add_approved(received_help=True,reported_employment=True) for _ in range(4)]
        summary=self.summary()
        self.assertEqual(summary["counts"],{"received_help":5,"found_training":5,"reported_employment":None})
        self.assertNotIn("reports",summary)
        self.add_approved(received_help=False,reported_employment=True)
        self.assertEqual(self.summary()["counts"],{"received_help":5,"found_training":5,"reported_employment":5})
        self.assertEqual(self.decide(ids[0],"withdrawn").status_code,200)
        self.assertEqual(self.summary()["counts"],{"received_help":None,"found_training":5,"reported_employment":None})
        self.assertEqual(self.decide(ids[0]).status_code,409)
        self.assertIn("not unique users",summary["definition"])

    def test_consent_scope_and_no_sensitive_input(self):
        for overrides in [{"consent":False},{"consent":1},{"found_training":None},{"found_training":"yes"},{"resource_id":123},
                          {"name":"Synthetic"},{"zip":"60000"},{"lat":41.0},{"text":"No free text allowed"},{"email":"fixture@example.test"}]:
            r=self.submit(self.payload(**overrides))
            self.assertEqual(r.status_code,422,r.text)
        self.assertEqual(self.submit(headers={"Origin":"https://evil.example"}).status_code,403)
        self.assertEqual(self.submit(headers={**ORIGIN,"Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.submit(self.payload(found_training=False)).status_code,201)
        self.assertEqual(self.queue().json()["items"][0]["found_training"],0)

    def test_dedup_idempotency_and_limits(self):
        p=self.payload()
        with patch.object(outcomes,"GLOBAL_LIMIT",1):
            self.assertEqual(self.submit(p).status_code,201)
            self.assertEqual(self.submit(p).status_code,201)
            self.assertEqual(self.submit({**p,"found_training":False}).status_code,409)
            self.assertEqual(self.submit(self.payload()).status_code,429)
        self.assertEqual(len(self.queue().json()["items"]),1)
        # Identical answer from another random submission can be genuine; never call them unique users.
        self.assertEqual(self.submit(self.payload()).status_code,201)

    def test_moderator_only_no_source_verification(self):
        self.assertEqual(self.submit().status_code,201)
        rid=self.queue().json()["items"][0]["id"]
        for h in ({}, {"X-HelpMap-Scoped-Token":CONTROL}, {"X-HelpMap-Scoped-Token":"wrong"}):
            self.assertEqual(self.queue(headers=h).status_code,401)
            self.assertEqual(self.decide(rid,headers={**ORIGIN,**h}).status_code,401)
        self.assertEqual(self.c.patch(f"/api/v2/admin/outcomes/{rid}",headers=SCOPE,json={"state":"approved","verified":True}).status_code,422)
        self.assertEqual(self.decide(rid,headers={**SCOPE,"Origin":"https://evil.example"}).status_code,403)
        self.assertEqual(self.decide(rid,"rejected").status_code,200)
        self.assertEqual(self.summary()["state"],"no_approved_reports")
        self.assertEqual(self.queue(state="rejected",headers=ADMIN).status_code,200)
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM community_reviews").fetchone()[0],0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM resource_feedback").fetchone()[0],0)
            columns={r[1] for r in conn.execute("PRAGMA table_info(outcome_reports)")}
            self.assertEqual(columns,{"id","submission_id","received_help","found_training","reported_employment","consent_version","created_at","state","moderated_at"})
        self.assertEqual(self.c.get("/api/v2/outcomes/summary").headers["cache-control"],"no-store")
        self.assertEqual(self.c.get("/api/v2/admin/outcomes").headers["cache-control"],"no-store")

    def test_legacy_review_not_recounted_as_outcome(self):
        p={"submission_id":str(uuid4()),"kind":"community","text":"Synthetic legacy community review fixture.","public_consent":True,"received_help":True}
        self.assertEqual(self.c.post("/api/v2/reviews",headers=ORIGIN,json=p).status_code,201)
        rid=self.c.get("/api/v2/admin/reviews",headers=ADMIN).json()["items"][0]["id"]
        self.assertEqual(self.c.patch(f"/api/v2/admin/reviews/{rid}",headers=ADMIN,json={"state":"approved"}).status_code,200)
        self.assertTrue(self.c.get("/api/v2/reviews").json()["items"][0]["received_help"])
        self.assertEqual(self.summary()["state"],"no_approved_reports")
