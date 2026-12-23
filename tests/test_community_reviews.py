import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("ADMIN_TOKEN","review-fixture-only")
from fastapi.testclient import TestClient
from app import db, community_reviews as reviews
from app.security import ADMIN_TOKEN
from main import create_app

ORIGIN={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
ADMIN={**ORIGIN,"X-Admin-Token":ADMIN_TOKEN}

class ReviewsTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        p=patch.object(db,"DB_PATH",Path(t.name)/"test.db");p.start();self.addCleanup(p.stop)
        self.c=TestClient(create_app());self.addCleanup(self.c.close)
    def payload(self,**kw):
        return {"submission_id":str(uuid4()),"kind":"community","text":"I found the service helpful and clear.","public_consent":True,**kw}
    def post(self,p,headers=ORIGIN):return self.c.post("/api/v2/reviews",json=p,headers=headers)
    def queue(self,state="pending"):
        return self.c.get("/api/v2/admin/reviews",params={"state":state},headers=ADMIN).json()["items"]
    def approve(self,i,**kw):
        return self.c.patch(f"/api/v2/admin/reviews/{i}",json={"state":"approved",**kw},headers=ADMIN)
    def public(self):return self.c.get("/api/v2/reviews").json()["items"]
    def test_consent_and_moderation_and_negative(self):
        self.assertEqual(self.post(self.payload(text="The page was confusing and I could not find help.",rating=1,found=False)).status_code,201)
        self.assertEqual(self.public(),[])
        self.assertEqual(self.c.get("/api/v2/admin/reviews").status_code,401)
        i=self.queue()[0]["id"];self.assertEqual(self.approve(i).status_code,200)
        self.assertEqual(self.public()[0]["rating"],1)
        self.assertEqual(self.public()[0]["verification"],{})
        self.assertNotIn("name",self.public()[0])
    def test_no_consent_stays_private(self):
        self.assertEqual(self.post(self.payload(public_consent=False)).status_code,201)
        self.assertEqual(self.approve(self.queue()[0]["id"]).status_code,409)
        self.assertEqual(self.public(),[])
    def test_cross_origin_body_and_pii(self):
        self.assertEqual(self.post(self.payload(),{"Origin":"https://other.test"}).status_code,403)
        self.assertEqual(self.post(self.payload(text="My email address is someone@example.test")).status_code,422)
        self.assertEqual(self.post(self.payload(name="A Reviewer")).status_code,422)
        self.assertEqual(self.post(self.payload(text="x"*20000)).status_code,413)
        self.assertEqual(self.post(self.payload(ssn="123456789")).status_code,422)
    def test_idempotency_and_duplicate(self):
        p=self.payload();self.assertEqual(self.post(p).status_code,201);self.assertEqual(self.post(p).status_code,201)
        self.assertEqual(self.post({**p,"text":"A different thoughtful review."}).status_code,409)
        self.assertEqual(self.post(self.payload()).status_code,409)
        self.assertEqual(len(self.queue()),1)
    def test_admin_verification_separate(self):
        self.post(self.payload(received_help=True))
        i=self.queue()[0]["id"]
        self.assertEqual(self.approve(i,verification={"outcome":True}).status_code,422)
        self.assertEqual(self.approve(i,verification={"credentials":True},evidence="Independent credential note").status_code,422)
        self.assertEqual(self.approve(i,verification={"outcome":True},evidence="Reviewed independent evidence; private reference").status_code,200)
        row=self.public()[0]
        self.assertEqual(row["verification"],{"outcome":True})
        self.assertNotIn("verification_evidence",row)
    def test_expert_named_consent_and_withdrawal(self):
        p=self.payload(kind="expert",review_date=str(date.today()),project_version="2bcf2a8",method="Local synthetic fixture testing",dimensions={"privacy":4},independence="independent",name="Fixture Reviewer",role="Engineer",profile="https://github.com/fixture",identity_consent=True)
        self.assertEqual(self.post(p).status_code,201);i=self.queue()[0]["id"]
        self.assertEqual(self.approve(i).status_code,200)
        self.assertEqual(self.public()[0]["name"],"Fixture Reviewer")
        self.assertEqual(self.public()[0]["verification"],{})
        self.assertEqual(self.c.patch(f"/api/v2/admin/reviews/{i}",json={"state":"withdrawn"},headers=ADMIN).status_code,200)
        self.assertEqual(self.public(),[])
        self.assertEqual(self.approve(i).status_code,409)
    def test_global_rate_limit(self):
        with patch.object(reviews,"GLOBAL_LIMIT",1):
            self.assertEqual(self.post(self.payload()).status_code,201)
            self.assertEqual(self.post(self.payload(text="A second independent review for the fixture.")).status_code,429)
    def test_resource_review_draft_or_removed_not_public(self):
        with db.get_conn() as conn:
            rid=conn.execute("INSERT INTO grants(title,category,status,lat,lng) VALUES ('Local fixture','jobs','published',42,-88)").lastrowid
        self.assertEqual(self.post(self.payload(resource_id=rid)).status_code,201)
        rid_review=self.queue()[0]["id"]
        self.assertEqual(self.approve(rid_review).status_code,200)
        self.assertEqual(self.public()[0]["resource_id"],rid)
        with db.get_conn() as conn:
            conn.execute("UPDATE grants SET status='draft' WHERE id=?",(rid,))
        self.assertEqual(self.public(),[])
        self.assertEqual(self.post(self.payload(resource_id=rid,text="A new resource review for a draft record.")).status_code,404)
    def test_verification_and_expert_invalid_shapes(self):
        self.assertEqual(self.post(self.payload(kind="expert",review_date=str(date.today()),project_version="2bcf2a8",method="Local test fixture",dimensions={"privacy":True})).status_code,422)
        self.assertEqual(self.post(self.payload(kind="expert",review_date=str(date.today()),project_version="2bcf2a8",method="Local test fixture",identity_consent=True,name="Fixture",profile="https://evil.invalid/collect")).status_code,422)
    def test_static_page(self):
        self.assertEqual(self.c.get("/reviews").status_code,200)
        self.assertIn("Independent Expert Reviews",self.c.get("/web/helpmap/reviews.html").text)
