import base64
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("ADMIN_TOKEN", "review-fixture-only")
from fastapi.testclient import TestClient
from app import db, review_quarantine as quarantine
from app.security import ADMIN_TOKEN
from main import create_app

ORIGIN = {"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
ADMIN = {**ORIGIN,"X-Admin-Token":ADMIN_TOKEN}
# Deliberately inert synthetic signature bytes; not a real PDF.
PDF = b"%PDF-1.4\nfixture-only\n%%EOF"


class QuarantineTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.q = self.root/"private"; self.q.mkdir(mode=0o700)
        p = patch.object(db,"DB_PATH",self.root/"main.db"); p.start(); self.addCleanup(p.stop)
        p = patch.dict(os.environ, {"HELPMAP_REVIEW_QUARANTINE_DIR": str(self.q)}); p.start(); self.addCleanup(p.stop)
        self.c = TestClient(create_app()); self.addCleanup(self.c.close)

    def expert(self, **overrides):
        p = {"submission_id":str(uuid4()),"kind":"expert","text":"Synthetic test evaluation only.","public_consent":False,
             "review_date":str(date.today()),"project_version":"fixture","method":"A simulated isolated test fixture",
             "evidence_use_consent":True,"attachment_consent":True,**overrides}
        return self.c.post("/api/v2/reviews", json=p, headers=ORIGIN),p

    def upload(self,p,**overrides):
        payload = {"submission_id":p["submission_id"],"upload_id":str(uuid4()),"media_type":"application/pdf",
                   "content":base64.b64encode(PDF).decode(),"consent":True,**overrides}
        return self.c.post("/api/v2/reviews/quarantine",json=payload,headers=ORIGIN),payload

    def metadata(self):
        return self.c.get("/api/v2/admin/reviews/quarantine",headers=ADMIN)

    def test_private_consent_metadata_and_no_release(self):
        result,p=self.expert(); self.assertEqual(result.status_code,201)
        r,_=self.upload(p); self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(r.json()["state"],"quarantined_not_scanned")
        self.assertEqual(self.c.get("/api/v2/reviews").json()["items"],[])
        self.assertEqual(self.c.get("/api/v2/admin/reviews/quarantine").status_code,401)
        m=self.metadata(); self.assertEqual(m.status_code,200,m.text)
        self.assertEqual(m.headers["cache-control"],"no-store")
        item=m.json()["items"][0]; self.assertEqual(item["scan_state"],"not_scanned")
        self.assertNotIn("content",item); self.assertNotIn("submission_id",item)
        self.assertEqual(self.c.get("/api/v2/reviews/quarantine/"+item["id"]).status_code,404)
        self.assertEqual(self.c.get("/web/quarantine.sqlite3").status_code,404)
        self.assertEqual(self.c.post("/api/v2/admin/reviews/quarantine/"+item["id"]+"/release",headers=ADMIN).status_code,404)
        self.assertEqual((self.q/"quarantine.sqlite3").stat().st_mode & 0o777,0o600)
        with sqlite3.connect(self.root/"main.db") as conn:
            self.assertIsNone(conn.execute("select name from sqlite_master where name='review_quarantine'").fetchone())

    def test_proof_optional_and_private(self):
        result,p=self.expert(public_consent=True,attachment_consent=False)
        self.assertEqual(result.status_code,201)
        row=self.c.get("/api/v2/admin/reviews",headers=ADMIN).json()["items"][0]
        self.assertTrue(row["payload"]["evidence_use_consent"])
        self.assertEqual(row["payload"]["evidence_consent_version"],"private-owner-counsel-uscis-v1")
        self.assertEqual(self.c.patch("/api/v2/admin/reviews/"+str(row["id"]),headers=ADMIN,json={"state":"approved"}).status_code,200)
        public=self.c.get("/api/v2/reviews").json()["items"][0]
        self.assertNotIn("evidence_use_consent",public);self.assertNotIn("evidence_consent_version",public)
        self.assertNotIn("attachment_consent",public)

    def test_consent_enforced(self):
        self.assertEqual(self.expert(evidence_use_consent=False)[0].status_code,422)
        r,p=self.expert(evidence_use_consent=False,attachment_consent=False);self.assertEqual(r.status_code,201)
        self.assertEqual(self.upload(p)[0].status_code,403)
        r,p=self.expert(); # duplicate text from prior fixture should use different text
        self.assertEqual(r.status_code,409)
        r,p=self.expert(text="A different synthetic evaluation fixture.");self.assertEqual(r.status_code,201)
        self.assertEqual(self.upload(p,consent=False)[0].status_code,422)
        self.assertEqual(self.upload(p,consent=1)[0].status_code,422)

    def test_disabled_and_path_permissions_fail_closed(self):
        r,p=self.expert();self.assertEqual(r.status_code,201)
        with patch.dict(os.environ,{"HELPMAP_REVIEW_QUARANTINE_DIR":""}):
            self.assertEqual(self.upload(p)[0].status_code,503)
        self.q.chmod(0o755)
        self.assertEqual(self.upload(p)[0].status_code,503)
        self.q.chmod(0o700)
        (self.q/"quarantine.sqlite3").symlink_to(self.root/"main.db")
        self.assertEqual(self.upload(p)[0].status_code,503)

    def test_type_encoding_size_origin_and_guessed_receipt(self):
        r,p=self.expert();self.assertEqual(r.status_code,201)
        for opts,status in [({"media_type":"application/zip"},422),({"content":"!!!!"},422),
                            ({"content":base64.b64encode(b"<svg></svg>").decode()},415),
                            ({"content":"A"*(quarantine.MAX_BODY+10)},413),
                            ({"submission_id":str(uuid4())},404)]:
            self.assertEqual(self.upload(p,**opts)[0].status_code,status)
        self.assertEqual(self.c.post("/api/v2/reviews/quarantine",json={},headers={"Origin":"https://evil.invalid"}).status_code,403)

    def test_replay_dedup_and_rate(self):
        r,p=self.expert();self.assertEqual(r.status_code,201)
        with patch.object(quarantine,"WINDOW_CAP",1):
            r,payload=self.upload(p);self.assertEqual(r.status_code,201)
            self.assertEqual(self.c.post("/api/v2/reviews/quarantine",json=payload,headers=ORIGIN).status_code,201)
            self.assertEqual(self.upload(p)[0].status_code,409)
            self.assertEqual(self.upload(p,content=base64.b64encode(PDF.replace(b"fixture",b"other")).decode())[0].status_code,429)
        self.assertEqual(len(self.metadata().json()["items"]),1)

    def test_withdrawn_review_cannot_upload(self):
        r,p=self.expert();self.assertEqual(r.status_code,201)
        row=self.c.get("/api/v2/admin/reviews",headers=ADMIN).json()["items"][0]
        self.assertEqual(self.c.patch("/api/v2/admin/reviews/"+str(row["id"]),headers=ADMIN,json={"state":"withdrawn"}).status_code,200)
        self.assertEqual(self.upload(p)[0].status_code,404)
