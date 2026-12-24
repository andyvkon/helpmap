import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import db

os.environ.setdefault("ADMIN_TOKEN", "feedback-test-only")
from app import resource_feedback as feedback
from app import staging_preview, staging_review_import
from app.security import ADMIN_TOKEN

class AccuracyFeedbackTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "fixture.db"
        change = patch.object(db, "DB_PATH", self.path)
        change.start()
        self.addCleanup(change.stop)
        db.init_db()
        with db.get_conn() as conn:
            conn.executemany("INSERT INTO grants(title,category,status,lat,lng,source_name,source_record_id) VALUES(?,?,?,?,?,?,?)",
            [("Public clinic","medical","published",42,-88,"test","p"),
             ("Hidden draft","jobs","draft",42,-88,"test","hidden"),
             ("Approved draft","jobs","draft",42,-88,"test","approved"),
             ("Restricted shelter","domestic-violence","draft",42,-88,"test","restricted")])
            for resource, source_id in [(3,"approved"),(4,"restricted")]:
                conn.execute("INSERT INTO resource_source_records(resource_id,source_name,source_record_id,raw_data,needs_review) VALUES(?,?,?,?,1)",
                             (resource,"test",source_id,'{"preview_review":"REVIEW_ONLY_RELEASE_PENDING"}'))
        app=FastAPI()
        app.include_router(feedback.router,prefix="/api")
        self.client=TestClient(app)
        self.endpoint="/api/v2/resources/feedback"
        self.headers={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
        self.admin={"X-Admin-Token": ADMIN_TOKEN}
        self.queue="/api/v2/admin/feedback"

    def payload(self, **kwargs):
        return dict(resource_id=1,submission_id=str(uuid4()),accurate=True,**{}) | kwargs

    def post(self, payload=None, headers=None):
        return self.client.post(self.endpoint,json=payload or self.payload(),headers=self.headers if headers is None else headers)

    def test_sqlite_feedback_cursor_and_reviewed_id_bounds(self):
        maximum=2**63-1
        for valid in (1, maximum):
            self.assertEqual(self.client.get(self.queue,params={"before":valid},headers=self.admin).status_code,200)
        self.assertEqual(self.post().status_code,201)
        rid=self.client.get(self.queue,headers=self.admin).json()["items"][0]["id"]
        for invalid in (0,-1,maximum+1,10**30):
            self.assertEqual(self.client.get(self.queue,params={"before":invalid},headers=self.admin).status_code,422)
            self.assertEqual(self.client.get(self.queue,params={"before":invalid}).status_code,401)
            route=f"{self.queue}/{invalid}/reviewed"
            self.assertEqual(self.client.patch(route,headers=self.admin).status_code,422)
            self.assertEqual(self.client.patch(route).status_code,401)
        self.assertEqual(self.client.patch(f"{self.queue}/{maximum}/reviewed",headers=self.admin).status_code,404)
        self.assertEqual(self.client.get(self.queue,headers=self.admin).json()["remaining"],1)
        self.assertEqual(self.client.patch(f"{self.queue}/{rid}/reviewed",headers=self.admin).status_code,200)
        self.assertEqual(self.client.get(self.queue,headers=self.admin).json()["remaining"],0)

    def test_yes_retry_and_admin_only(self):
        p=self.payload()
        self.assertEqual(self.post(p).status_code,201)
        self.assertEqual(self.post(p).status_code,201)
        self.assertEqual(self.post(p|{"accurate":False,"reasons":["hours"]}).status_code,409)
        self.assertEqual(self.client.get(self.queue).status_code,401)
        self.assertEqual(self.client.get(self.queue,headers=self.admin).json()["remaining"],1)
        self.assertEqual(self.client.get(self.endpoint).status_code,405)
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT status FROM grants WHERE id=1").fetchone()[0],"published")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM resource_feedback").fetchone()[0],1)

    def test_negative_and_review(self):
        self.assertEqual(self.post(self.payload(accurate=False,reasons=["hours"],note="The hours differ")).status_code,201)
        item=self.client.get(self.queue,headers=self.admin).json()["items"][0]
        self.assertEqual(item["reasons"],["hours"])
        self.assertEqual(item["note"],"The hours differ")
        self.assertNotIn("submission_id",item)
        self.assertEqual(self.client.patch(f"{self.queue}/{item['id']}/reviewed").status_code,401)
        self.assertEqual(self.client.patch(f"{self.queue}/{item['id']}/reviewed",headers=self.admin).status_code,200)
        self.assertEqual(self.client.get(self.queue,headers=self.admin).json()["remaining"],0)
        self.assertEqual(self.client.get(self.queue+"?reviewed=true",headers=self.admin).json()["remaining"],1)

    def test_visibility_in_production_and_staging(self):
        for resource in [2,3,4,999]:
            self.assertEqual(self.post(self.payload(resource_id=resource)).status_code,404)
        folder=self.path.parent
        (folder/"approved_draft_fingerprints.txt").touch()
        (folder/"withdrawn_draft_fingerprints.txt").touch()
        with patch.object(feedback,"STAGING_DB",self.path), patch.object(staging_review_import,"STAGING_DB",self.path), patch.object(staging_preview,"DATA",folder):
            for resource in [2,4,999]:
                self.assertEqual(self.post(self.payload(resource_id=resource)).status_code,404)
            self.assertEqual(self.post(self.payload(resource_id=3)).status_code,201)
            with db.get_conn() as conn:
                self.assertEqual(conn.execute("SELECT status FROM grants WHERE id=3").fetchone()[0],"draft")

    def test_request_constraints(self):
        self.assertEqual(self.post(headers={}).status_code,403)
        self.assertEqual(self.post(headers={"Origin":"https://evil.example"}).status_code,403)
        self.assertEqual(self.post(headers=self.headers|{"Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.client.post(self.endpoint,content="z",headers=self.headers).status_code,415)
        self.assertEqual(self.client.post(self.endpoint,content="z"*4097,headers=self.headers|{"Content-Type":"application/json"}).status_code,413)
        for p in [self.payload(accurate=False), self.payload(accurate="yes"),self.payload(reasons=["hours"]),
                  self.payload(accurate=False,reasons=["bogus"]), self.payload(accurate=False,reasons=["other"],note="me@example.org"),
                  self.payload(accurate=False,reasons=["other"],note="x"*301),self.payload(resource_id="1"),self.payload(name="private")]:
            self.assertEqual(self.post(p).status_code,422)
        self.assertEqual(self.client.get(self.queue,headers=self.admin).json()["remaining"],0)

    def test_rate_limit_and_retry(self):
        with patch.object(feedback,"RESOURCE_LIMIT",2):
            p=self.payload()
            self.assertEqual(self.post(p).status_code,201)
            self.assertEqual(self.post().status_code,201)
            self.assertEqual(self.post().status_code,429)
            self.assertEqual(self.post(p).status_code,201)

if __name__=="__main__":
    unittest.main()
