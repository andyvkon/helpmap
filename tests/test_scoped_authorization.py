"""Synthetic scope-isolation/security regression. Never uses live credentials."""
import io
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("ADMIN_TOKEN","isolated-scope-admin-fixture")
from fastapi.testclient import TestClient
from app import db
from app.security import ADMIN_TOKEN
from main import create_app

CONTROL="control_fixture_only_"+"A"*32
MODERATOR="moderator_fixture_only_"+"B"*32
C="/api/v2/control-center/summary"
R="/api/v2/admin/reviews"
ORIGIN={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
ADMIN={"X-Admin-Token":ADMIN_TOKEN}
def scoped(token):return {"X-HelpMap-Scoped-Token":token}


class ScopedAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(db,"DB_PATH",Path(self.folder)/"fixture.db"))
        self.enterContext(patch.dict(os.environ,{"HELPMAP_CONTROL_CENTER_TOKEN":CONTROL,
            "HELPMAP_REVIEW_MODERATOR_TOKEN":MODERATOR,"HELPMAP_PUBLIC_ORIGINS":"https://partner.example",
            "HELPMAP_REVIEW_QUARANTINE_DIR":""}))
        self.c=self.enterContext(TestClient(create_app()))
        with db.get_conn() as conn:
            self.rid=conn.execute("INSERT INTO grants(title,category,status,lat,lng) VALUES ('Synthetic draft','legal','draft',42,-88)").lastrowid

    def test_scope_separation(self):
        self.assertEqual(self.c.get(C,headers=scoped(CONTROL)).status_code,200)
        self.assertEqual(self.c.get(R,headers=scoped(CONTROL)).status_code,401)
        self.assertEqual(self.c.get(R,headers=scoped(MODERATOR)).status_code,200)
        self.assertEqual(self.c.get(C,headers=scoped(MODERATOR)).status_code,401)
        for token in (CONTROL,MODERATOR):
            for path in (C,R):
                self.assertEqual(self.c.get(path,headers={"X-Admin-Token":token}).status_code,401)
            self.assertEqual(self.c.get(C+"?token="+token).status_code,401)
            self.assertEqual(self.c.get(R,headers={"Cookie":"token="+token}).status_code,401)

    def test_scope_never_grants_import_resource_edits_or_private_attachment_metadata(self):
        for token in (CONTROL,MODERATOR):
            for headers in (scoped(token),{"X-Admin-Token":token}):
                for method,path in [
                    ("GET","/api/v2/grants/?include_status=published,draft"),
                    ("GET","/api/v2/statistics?scope=review"),
                    ("GET","/api/v2/admin/feedback"),
                    ("GET","/api/v2/admin/reviews/quarantine"),
                    ("PATCH",f"/api/v2/grants/{self.rid}/publish"),
                    ("PATCH","/api/v2/admin/feedback/1/reviewed"),
                    ("POST","/api/v2/staging/review-import/preview"),
                    ("POST","/api/v2/staging/review-import/apply"),
                ]:
                    with self.subTest(method=method,path=path):
                        r=self.c.request(method,path,headers=headers,json={"csv_text":"synthetic"} if method=="POST" else None)
                        self.assertEqual(r.status_code,401,r.text)
        with db.get_conn() as conn:self.assertEqual(conn.execute("SELECT status FROM grants WHERE id=?",(self.rid,)).fetchone()[0],"draft")

    def test_review_moderator_can_review_but_not_map(self):
        p={"submission_id":str(uuid4()),"kind":"community","public_consent":True,
            "text":"A synthetic review moderation fixture, not a real testimonial."}
        self.assertEqual(self.c.post("/api/v2/reviews",json=p,headers=ORIGIN).status_code,201)
        review=self.c.get(R,headers=scoped(MODERATOR)).json()["items"][0]
        decision={"state":"approved"}
        wrong=self.c.patch(f"{R}/{review['id']}",headers={**ORIGIN,**scoped(CONTROL)},json=decision)
        self.assertEqual(wrong.status_code,401)
        cross=self.c.patch(f"{R}/{review['id']}",headers={"Origin":"https://evil.example",**scoped(MODERATOR)},json=decision)
        self.assertEqual(cross.status_code,403)
        self.assertEqual(self.c.get("/api/v2/reviews").json()["items"],[])
        ok=self.c.patch(f"{R}/{review['id']}",headers={**ORIGIN,**scoped(MODERATOR)},json=decision)
        self.assertEqual(ok.status_code,200)
        self.assertEqual(self.c.get("/api/v2/reviews").json()["items"][0]["text"],p["text"])

    def test_admin_existing_compatibility_and_scope_disabled_by_default(self):
        for path in (C,R):
            self.assertEqual(self.c.get(path,headers=ADMIN).status_code,200)
            self.assertEqual(self.c.get(path,headers=scoped(ADMIN_TOKEN)).status_code,200)
        self.assertEqual(self.c.get("/api/v2/grants/?include_status=draft",headers=ADMIN).status_code,200)
        self.assertEqual(self.c.get("/api/v2/grants/?include_status=draft",headers=scoped(ADMIN_TOKEN)).status_code,401)
        with patch.dict(os.environ,{"HELPMAP_CONTROL_CENTER_TOKEN":"","HELPMAP_REVIEW_MODERATOR_TOKEN":""}):
            off=self.enterContext(TestClient(create_app()))
            for path in (C,R):
                self.assertEqual(off.get(path,headers=ADMIN).status_code,200)
                self.assertEqual(off.get(path,headers=scoped(ADMIN_TOKEN)).status_code,200)
                for token in (CONTROL,MODERATOR):self.assertEqual(off.get(path,headers=scoped(token)).status_code,401)

    def test_invalid_optional_credentials_fail_closed_without_disclosure(self):
        for bad in ("x","value with spaces","t"*129,ADMIN_TOKEN):
            with patch.dict(os.environ,{"HELPMAP_CONTROL_CENTER_TOKEN":bad}):
                with self.assertRaises(RuntimeError) as cm:create_app()
                if len(bad)>2:self.assertNotIn(bad,str(cm.exception))
        with patch.dict(os.environ,{"HELPMAP_REVIEW_MODERATOR_TOKEN":CONTROL}):
            with self.assertRaises(RuntimeError) as cm:create_app()
            self.assertNotIn(CONTROL,str(cm.exception))

    def test_duplicate_mixed_headers_and_auth_failure_privacy(self):
        bad="unique_invalid_credential_fixture_"+"X"*32
        stream=io.StringIO(); handler=logging.StreamHandler(stream)
        root=logging.getLogger();root.addHandler(handler);self.addCleanup(root.removeHandler,handler)
        for h in [
            {},
            scoped(bad),
            [("X-HelpMap-Scoped-Token",CONTROL),("X-HelpMap-Scoped-Token",CONTROL)],
            [("X-Admin-Token",ADMIN_TOKEN),("X-HelpMap-Scoped-Token",CONTROL)],
            [("X-Admin-Token",ADMIN_TOKEN),("X-Admin-Token",ADMIN_TOKEN)],
            scoped(CONTROL+" "),
        ]:
            r=self.c.get(C,headers=h)
            self.assertEqual(r.status_code,401,r.text)
            self.assertEqual(r.json(),{"detail":"Valid authorized token required"})
            self.assertEqual(r.headers["cache-control"],"no-store")
            self.assertEqual(r.headers["referrer-policy"],"no-referrer")
            for t in (CONTROL,MODERATOR,bad,ADMIN_TOKEN):self.assertNotIn(t,r.text+str(r.headers))
        for t in (CONTROL,MODERATOR,bad,ADMIN_TOKEN):self.assertNotIn(t,stream.getvalue())
        # No credential content is retained by aggregate metrics.
        metric=self.c.get(C,headers=scoped(CONTROL)).json()
        self.assertGreaterEqual(metric["control_center_authorization_denials"],6)
        for t in (CONTROL,MODERATOR,bad,ADMIN_TOKEN):self.assertNotIn(t,str(metric))

    def test_cross_origin_cannot_send_scoped_header(self):
        r=self.c.options(C,headers={"Origin":"https://partner.example","Access-Control-Request-Method":"GET",
                                    "Access-Control-Request-Headers":"X-HelpMap-Scoped-Token"})
        self.assertIn(r.status_code,(400,405))
        self.assertNotIn("access-control-allow-origin",r.headers)
        self.assertNotIn("access-control-allow-credentials",r.headers)
