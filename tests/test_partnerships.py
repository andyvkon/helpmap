"""Isolated integration/contract tests; never open the resource DB or contact external services."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("ADMIN_TOKEN","partnership-test-only")
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import partnerships as partners
from app import partnership_store
from app.security import ADMIN_TOKEN, AdminCredentialHeaderGuard, configure_scoped_credentials

ORIGIN={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
OWNER={"X-Admin-Token":ADMIN_TOKEN}

class PartnershipTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.root.chmod(0o700)
        self.file=self.root/"partnership.sqlite"
        env=patch.dict(os.environ,{"HELPMAP_PARTNERSHIP_DB":str(self.file),"HELPMAP_REVIEW_MODERATOR_TOKEN":"m"*32,"HELPMAP_CONTROL_CENTER_TOKEN":"c"*32});env.start();self.addCleanup(env.stop)
        partners.init_private_db()
        app=FastAPI();configure_scoped_credentials(app);app.add_middleware(AdminCredentialHeaderGuard);app.include_router(partners.router,prefix="/api")
        self.c=TestClient(app);self.addCleanup(self.c.close)
    def payload(self,**kw):return {"submission_id":str(uuid4()),"name":"Synthetic Liaison","organization":"Fixture Nonprofit","email":"fixture@example.org","proposal":"We would like to coordinate employment referrals.","consent":True,**kw}
    def post(self,p,headers=ORIGIN):return self.c.post("/api/v2/partnerships",json=p,headers=headers)
    def inbox(self,headers=OWNER,**params):return self.c.get("/api/v2/admin/partnerships",headers=headers,params=params)
    def test_sqlite_inbox_and_reviewed_id_bounds(self):
        maximum=2**63-1
        for valid in (1,maximum):
            self.assertEqual(self.inbox(before=valid).status_code,200)
        self.assertEqual(self.post(self.payload()).status_code,201)
        rid=self.inbox().json()["items"][0]["id"]
        for invalid in (0,-1,maximum+1,10**30):
            self.assertEqual(self.inbox(before=invalid).status_code,422)
            self.assertEqual(self.inbox({},before=invalid).status_code,401)
            route=f"/api/v2/admin/partnerships/{invalid}/reviewed"
            self.assertEqual(self.c.patch(route,headers=OWNER).status_code,422)
            self.assertEqual(self.c.patch(route).status_code,401)
        self.assertEqual(self.c.patch(f"/api/v2/admin/partnerships/{maximum}/reviewed",headers=OWNER).status_code,404)
        self.assertIsNone(self.inbox().json()["items"][0]["reviewed_at"])
        self.assertEqual(self.c.patch(f"/api/v2/admin/partnerships/{rid}/reviewed",headers=OWNER).status_code,200)

    def test_private_consent_idempotence(self):
        p=self.payload()
        self.assertEqual(self.c.get("/api/v2/partnerships/status").json(),{"available":True})
        self.assertEqual(self.post(p).json(),{"ok":True})
        self.assertEqual(self.post(p).status_code,201)
        self.assertEqual(self.post(dict(p,proposal="A different proposal for employment support.")).status_code,409)
        self.assertEqual(self.post(self.payload()).status_code,409)
        self.assertEqual(self.c.get("/api/v2/partnerships").status_code,405)
        rows=self.inbox().json()["items"];self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["email"],p["email"])
        self.assertEqual(rows[0]["consent_version"],partners.CONSENT_VERSION)
        self.assertNotIn("fingerprint",rows[0]);self.assertNotIn("submission_id",rows[0])
        with sqlite3.connect(self.file) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            names={r[1] for r in db.execute("PRAGMA table_info(partnership_inbox)")}
            self.assertFalse({"ip","user_agent","website","cookie","location"}&names)
        self.assertEqual(self.file.stat().st_mode&0o777,0o600)
    def test_owner_only(self):
        self.post(self.payload())
        for headers in ({},{"X-Admin-Token":"bad"},{"X-HelpMap-Scoped-Token":"c"*32},{"X-HelpMap-Scoped-Token":"m"*32},{"X-Admin-Token":ADMIN_TOKEN,"X-HelpMap-Scoped-Token":ADMIN_TOKEN}):
            self.assertEqual(self.inbox(headers).status_code,401)
            self.assertEqual(self.c.patch("/api/v2/admin/partnerships/1/reviewed",headers=headers).status_code,401)
        self.assertEqual(self.c.patch("/api/v2/admin/partnerships/1/reviewed",headers=OWNER).status_code,200)
        self.assertIsNotNone(self.inbox().json()["items"][0]["reviewed_at"])
    def test_validation_and_spam(self):
        for kw in ({"consent":False},{"consent":"true"},{"email":"bad email"},{"website":"spam"},{"proposal":"Include case number 123-45-6789 and private info."},{"proposal":"Please contact personal@example.org urgently."},{"proposal":"Visit https://fake.example/ for more information."},{"proposal":"<b>unsafe HTML content in proposal</b>"},{"proposal":"Too short"},{"unexpected":"value"}):
            result=self.post(self.payload(**kw))
            self.assertEqual(result.status_code,422,kw)
        self.assertEqual(self.post(self.payload(),{"Origin":"https://evil.example"}).status_code,403)
        self.assertEqual(self.post(self.payload(),{**ORIGIN,"Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.c.post("/api/v2/partnerships",data="a=2",headers=ORIGIN).status_code,415)
        self.assertEqual(self.c.post("/api/v2/partnerships",content="x"*4097,headers={**ORIGIN,"Content-Type":"application/json"}).status_code,413)
        self.assertEqual(self.inbox().json()["items"],[])
    def test_rate_and_retention(self):
        with patch.object(partners,"CONTACT_LIMIT",1):
            self.assertEqual(self.post(self.payload()).status_code,201)
            self.assertEqual(self.post(self.payload(proposal="A second collaboration plan for this organization.")).status_code,429)
        with patch.object(partners,"GLOBAL_LIMIT",1):
            self.assertEqual(self.post(self.payload(email="another@example.org")).status_code,429)
        with patch.object(partners.time,"time",return_value=partners.time.time()+partners.RETENTION+1):
            self.assertEqual(self.inbox().json()["items"],[])
        with sqlite3.connect(self.file) as db:self.assertEqual(db.execute("SELECT COUNT(*) FROM partnership_inbox").fetchone()[0],0)
    def test_fail_closed_no_creation_from_request(self):
        self.file.unlink()
        self.assertEqual(self.c.get("/api/v2/partnerships/status").status_code,503)
        self.assertEqual(self.post(self.payload()).status_code,503)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.inbox().status_code,503)
        partners.init_private_db()
        self.file.chmod(0o644)
        self.assertEqual(self.post(self.payload()).status_code,503)
        self.file.chmod(0o600)
    def test_credential_free_empty_activation_backup(self):
        backup=partnership_store.backup_empty()
        self.assertEqual(backup.stat().st_mode&0o777,0o600)
        with sqlite3.connect(backup) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM partnership_inbox").fetchone()[0],0)
        self.assertEqual(self.post(self.payload()).status_code,201)
        with self.assertRaisesRegex(RuntimeError,"nonempty"):partnership_store.backup_empty()
        with patch.object(partners.time,"time",return_value=partners.time.time()+partners.RETENTION+1):
            self.assertEqual(self.inbox().json()["items"],[])
        # Even after retention purge, do not copy a previously used database.
        with self.assertRaisesRegex(RuntimeError,"nonempty"):partnership_store.backup_empty()
        with sqlite3.connect(backup) as db:self.assertEqual(db.execute("SELECT COUNT(*) FROM partnership_inbox").fetchone()[0],0)
    def test_pagination_and_copy_rehearsal(self):
        for i in range(3):self.assertEqual(self.post(self.payload(email=f"fixture{i}@example.org",proposal=f"Proposal {i}: coordinate local workforce support.")).status_code,201)
        first=self.inbox(limit=2).json()
        second=self.inbox(before=first["next_before"],limit=2).json()
        self.assertEqual(len(first["items"])+len(second["items"]),3)
        backup=self.root/"copy.sqlite"
        with sqlite3.connect(self.file) as source,sqlite3.connect(backup) as target:source.backup(target)
        with sqlite3.connect(backup) as copied:
            self.assertEqual(copied.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(copied.execute("SELECT COUNT(*) FROM partnership_inbox").fetchone()[0],3)

if __name__=="__main__":unittest.main()
