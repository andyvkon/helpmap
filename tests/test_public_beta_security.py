"""Synthetic, local security release gates; never test live deployment or real data."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("ADMIN_TOKEN","public-beta-fixture-only")
from fastapi.testclient import TestClient
from app import db
from app.security import ADMIN_TOKEN
from main import create_app

ORIGIN={"Origin":"https://myhelpmap.com","Sec-Fetch-Site":"same-origin"}
ADMIN={"X-Admin-Token":ADMIN_TOKEN}


class PublicBetaSecurity(unittest.TestCase):
    def setUp(self):
        self.folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(db,"DB_PATH",Path(self.folder)/"isolated.db"))
        self.enterContext(patch.dict(os.environ,{"HELPMAP_PUBLIC_ORIGINS":"https://partner.example","HELPMAP_REVIEW_QUARANTINE_DIR":""}))
        self.c=self.enterContext(TestClient(create_app()))
        with db.get_conn() as conn:
            conn.execute("INSERT INTO grants(title,address,category,status,state,lat,lng) VALUES ('Public fixture','Public fixture address','legal','published','IL',42,-88)")
            self.private_id=conn.execute("INSERT INTO grants(title,address,category,status,state,lat,lng) VALUES ('Private fixture','PRIVATE_SYNTHETIC_MARKER','domestic-violence','draft','IL',42,-88)").lastrowid

    def test_public_scope_never_contains_private_fixture(self):
        paths=["/api/v2/grants/","/api/v2/resources/nearby?lat=42&lng=-88",
               "/api/v2/resources/viewport?south=41&north=43&west=-89&east=-87",
               "/api/v2/resources/state-coverage?state=IL","/api/v2/resources/state-coverage",
               "/api/v2/resources/viewport-counts?south=41&north=43&west=-89&east=-87","/api/v2/statistics"]
        for path in paths:
            with self.subTest(path=path):
                r=self.c.get(path); self.assertEqual(r.status_code,200,r.text)
                self.assertNotIn("PRIVATE_SYNTHETIC_MARKER",r.text);self.assertNotIn("Private fixture",r.text)
                self.assertEqual(r.headers.get("cache-control"),"no-store")

    def test_non_staging_cannot_request_pending_scope_even_with_admin(self):
        paths=["/api/v2/resources/nearby?lat=42&lng=-88&include_pending=true",
               "/api/v2/resources/viewport?south=41&north=43&west=-89&east=-87&include_pending=true",
               "/api/v2/resources/state-coverage?state=IL&include_pending=true",
               "/api/v2/resources/viewport-counts?south=41&north=43&west=-89&east=-87&include_pending=true",
               "/api/v2/statistics?scope=staging"]
        for path in paths:
            with self.subTest(path=path):
                r=self.c.get(path,headers=ADMIN)
                self.assertEqual(r.status_code,404,r.text);self.assertNotIn("PRIVATE_SYNTHETIC_MARKER",r.text)
        for endpoint in ["preview","apply"]:
            r=self.c.post("/api/v2/staging/review-import/"+endpoint,json={"csv_text":"fixture"},headers=ADMIN)
            self.assertEqual(r.status_code,404,r.text)

    def test_admin_mutations_and_private_queries_require_token(self):
        paths=[("get","/api/v2/grants/?include_status=published,draft"),
               ("get","/api/v2/admin/feedback"),("get","/api/v2/statistics?scope=review"),
               ("post","/api/v2/grants/"),("patch",f"/api/v2/grants/{self.private_id}/publish"),
               ("patch",f"/api/v2/grants/{self.private_id}/unpublish"),
               ("patch","/api/v2/admin/feedback/1/reviewed"),
               ("post","/api/v2/staging/review-import/preview"),("post","/api/v2/staging/review-import/apply")]
        for method,path in paths:
            for h in [{},{"X-Admin-Token":"wrong-fixture"},{"Cookie":f"ADMIN_TOKEN={ADMIN_TOKEN}"}]:
                with self.subTest(path=path,auth=bool(h)):
                    r=self.c.request(method,path,headers=h,json={} if method=="post" else None)
                    self.assertEqual(r.status_code,401,r.text)
                    self.assertEqual(r.headers["cache-control"],"no-store")
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT status FROM grants WHERE id=?",(self.private_id,)).fetchone()[0],"draft")

    def test_ambiguous_admin_header_guard_is_consistent_across_api(self):
        paths=[("get","/api/v2/statistics?scope=review"),("get","/api/v2/admin/feedback"),
               ("get","/api/v2/admin/reviews"),("post","/api/v2/staging/review-import/preview"),
               ("patch",f"/api/v2/grants/{self.private_id}/publish")]
        invalid=[
            [("X-Admin-Token",ADMIN_TOKEN),("x-admin-token",ADMIN_TOKEN)],
            [("X-Admin-Token",ADMIN_TOKEN),("X-HelpMap-Scoped-Token",ADMIN_TOKEN)],
            [("X-Admin-Token","X"*4097)],
            [("X-HelpMap-Scoped-Token",ADMIN_TOKEN),("X-HelpMap-Scoped-Token","OTHER_SYNTHETIC")],
        ]
        for method,path in paths:
            for headers in invalid:
                with self.subTest(path=path,headers=len(headers)):
                    r=self.c.request(method,path,headers=headers,json={} if method=="post" else None)
                    self.assertEqual(r.status_code,401,r.text)
                    self.assertEqual(r.headers["cache-control"],"no-store")
                    self.assertEqual(r.headers["referrer-policy"],"no-referrer")
                    self.assertNotIn(ADMIN_TOKEN,r.text)
                    self.assertNotIn("OTHER_SYNTHETIC",r.text)
        self.assertEqual(self.c.get("/api/v2/statistics?scope=review",headers=ADMIN).status_code,200)
        self.assertEqual(self.c.get("/api/v2/resources/state-coverage").status_code,200)
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT status FROM grants WHERE id=?",(self.private_id,)).fetchone()[0],"draft")

    def test_cross_origin_preflight_cannot_send_admin_header(self):
        for method in ["GET","PATCH","POST"]:
            r=self.c.options("/api/v2/grants/",headers={"Origin":"https://partner.example",
                "Access-Control-Request-Method":method,"Access-Control-Request-Headers":"X-Admin-Token"})
            self.assertEqual(r.status_code,400)
            self.assertNotIn("access-control-allow-credentials",r.headers)
        r=self.c.get("/api/v2/grants/",headers={"Origin":"https://partner.example"})
        self.assertEqual(r.headers["access-control-allow-origin"],"https://partner.example")
        self.assertNotIn("access-control-allow-credentials",r.headers)

    def test_feedback_cannot_target_private_record_or_accept_cross_site(self):
        p={"resource_id":self.private_id,"submission_id":str(uuid4()),"accurate":True}
        self.assertEqual(self.c.post("/api/v2/resources/feedback",headers=ORIGIN,json=p).status_code,404)
        self.assertEqual(self.c.post("/api/v2/resources/feedback",headers={"Origin":"https://evil.example"},json=p).status_code,403)
        self.assertEqual(self.c.post("/api/v2/resources/feedback",headers={**ORIGIN,"Sec-Fetch-Site":"cross-site"},json=p).status_code,403)

    def test_headers_hide_token_and_prevent_framing(self):
        for path in ["/web/admin.html","/api/v2/admin/feedback","/api/v2/grants/"]:
            r=self.c.get(path)
            self.assertEqual(r.headers["x-content-type-options"],"nosniff")
            self.assertEqual(r.headers["x-frame-options"],"DENY")
            self.assertEqual(r.headers["referrer-policy"],"no-referrer")
            self.assertEqual(r.headers["cache-control"],"no-store")
            self.assertNotIn(ADMIN_TOKEN,r.text)

    def test_strict_public_shell_csp_and_permissions(self):
        for name in ("resource","roadmap","impact","reviews","services","statistics","favorites"):
            r=self.c.get("/web/helpmap/"+name+".html")
            self.assertEqual(r.status_code,200,name)
            policy=r.headers["content-security-policy"]
            for directive in ("default-src 'none'","script-src 'self'","style-src 'self'","connect-src 'self'",
                              "frame-ancestors 'none'","form-action 'none'","object-src 'none'"):
                self.assertIn(directive,policy,name)
            self.assertNotIn("unsafe-inline",policy)
            self.assertNotIn("unsafe-eval",policy)
            self.assertEqual(r.headers["referrer-policy"],"no-referrer")
            self.assertEqual(r.headers["cache-control"],"no-store")
            self.assertEqual(r.headers["permissions-policy"],"geolocation=(), camera=(), microphone=()")
        map_page=self.c.get("/web/helpmap/index.html")
        self.assertEqual(map_page.status_code,200)
        self.assertNotIn("content-security-policy",map_page.headers)
        self.assertIn("geolocation=(self)",map_page.headers["permissions-policy"])
        self.assertEqual(self.c.get("/api/v2/statistics").status_code,200)

    def test_optional_reviews_candidate_private_scope(self):
        # Applies when the independently reviewed candidate is integrated.
        if self.c.get("/api/v2/reviews").status_code == 404:
            self.skipTest("Reviews candidate not installed")
        for path in ["/api/v2/admin/reviews","/api/v2/admin/reviews/quarantine"]:
            r=self.c.get(path)
            self.assertEqual(r.status_code,401)
            self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(self.c.get("/api/v2/reviews").json()["items"],[])
        self.assertEqual(self.c.post("/api/v2/reviews/quarantine",json={},headers=ORIGIN).status_code,503)
