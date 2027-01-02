import hashlib
import os
import sqlite3
import time
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
with TemporaryDirectory() as bootstrap, patch.object(db, "DB_PATH", Path(bootstrap) / "bootstrap.db"), patch.dict(os.environ, {"ADMIN_TOKEN": os.environ.get("ADMIN_TOKEN", "synthetic-owner-dashboard-test")}):
    from main import create_app

from app.owner_dashboard import OwnerSessions, COOKIE, PREFIX, ORIGIN, HASH_ROUNDS

PASSWORD = "fixture-only-long-password"
SALT = b"\x11" * 16
VERIFIER = (SALT, hashlib.pbkdf2_hmac("sha256", PASSWORD.encode(), SALT, HASH_ROUNDS))
TOKEN = "synthetic-owner-dashboard-test"
ORIGIN_HEADERS = {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}


class OwnerDashboardTest(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(db, "DB_PATH", Path(self.folder) / "fixture.db"))
        self.enterContext(patch("app.security.ADMIN_TOKEN", TOKEN))
        self.enterContext(patch.dict(os.environ, {"HELPMAP_PUBLIC_ORIGINS":"https://allow.example"}))
        self.app = create_app()
        self.app.state.owner_sessions=OwnerSessions(VERIFIER)
        self.client = self.enterContext(TestClient(self.app, base_url=ORIGIN))

    def login(self):
        return self.client.post(PREFIX+"/login",json={"password":PASSWORD},headers=ORIGIN_HEADERS)

    def test_session_owner_only_and_read_only(self):
        r=self.client.get("/owner-dashboard", follow_redirects=False)
        self.assertEqual(r.status_code,307)
        self.assertEqual(r.headers["location"],"/web/owner-dashboard.html")
        shell=self.client.get(r.headers["location"])
        self.assertEqual(shell.status_code,200)
        self.assertEqual(shell.headers["cache-control"],"no-store")
        self.assertIn("default-src 'none'",shell.headers["content-security-policy"])
        self.assertNotIn("X-Admin-Token",shell.text)
        self.assertEqual(self.client.get(PREFIX+"/session").json(),{"status":"signed_out"})
        self.assertEqual(self.client.get(PREFIX+"/summary").status_code,401)
        self.assertEqual(self.client.get(PREFIX+"/summary",headers={"X-Admin-Token":TOKEN}).status_code,401)
        r=self.login()
        self.assertEqual(r.status_code,200)
        cookie=r.headers["set-cookie"]
        self.assertIn(COOKIE+"=",cookie)
        for attr in ("HttpOnly","Secure","SameSite=strict","Path=/"):
            self.assertIn(attr,cookie)
        self.assertNotIn(PASSWORD,r.text)
        self.assertNotIn(TOKEN,r.text)
        self.assertEqual(self.client.get(PREFIX+"/session").json()["status"],"signed_in")
        data=self.client.get(PREFIX+"/summary?hours=24")
        self.assertEqual(data.status_code,200)
        self.assertIn("visit_metrics",data.json())
        self.assertIn("anonymous_event_analytics",data.json())
        self.assertNotIn(TOKEN,data.text)
        self.assertEqual(data.headers["cache-control"],"no-store")
        for path in ("/api/v2/control-center/summary","/api/v2/admin/resources","/api/v2/admin/security-events"):
            self.assertEqual(self.client.get(path).status_code,401, path)
        self.assertEqual(self.client.post("/api/v2/admin/security-events/block",json={"ip":"192.0.2.1","minutes":1,"reason":"operator_review"},headers=ORIGIN_HEADERS).status_code,401)
        self.assertNotIn("access-control-allow-origin",self.client.get(PREFIX+"/summary",headers={"Origin":"https://allow.example"}).headers)

    def test_logout_requires_origin_and_csrf_then_revokes(self):
        csrf=self.login().json()["csrf"]
        raw=self.client.cookies.get(COOKIE)
        self.assertEqual(self.client.post(PREFIX+"/logout",headers=ORIGIN_HEADERS).status_code,403)
        self.assertEqual(self.client.post(PREFIX+"/logout",headers={"Origin":"https://elsewhere.example","X-Owner-CSRF":csrf}).status_code,403)
        self.assertEqual(self.client.post(PREFIX+"/logout",headers={**ORIGIN_HEADERS,"X-Owner-CSRF":csrf}).status_code,200)
        self.assertEqual(self.client.get(PREFIX+"/summary").status_code,401)
        with TestClient(self.app,base_url=ORIGIN,cookies={COOKIE:raw}) as other:
            self.assertEqual(other.get(PREFIX+"/summary").status_code,401)

    def test_disabled_and_login_admission(self):
        self.app.state.owner_sessions=OwnerSessions()
        self.assertEqual(self.client.get(PREFIX+"/session").status_code,503)
        self.assertEqual(self.login().status_code,503)
        self.assertEqual(self.client.get(PREFIX+"/summary").status_code,503)
        self.app.state.owner_sessions=OwnerSessions(VERIFIER)
        self.assertEqual(self.client.post(PREFIX+"/login",json={"password":PASSWORD}).status_code,403)
        self.assertEqual(self.client.post(PREFIX+"/login",json={"password":PASSWORD},headers={"Origin":"https://elsewhere.example"}).status_code,403)
        self.assertEqual(self.client.post(PREFIX+"/login",json={"password":PASSWORD,"token":"bad"},headers=ORIGIN_HEADERS).status_code,422)
        r=self.client.post(PREFIX+"/login",json={"password":"wrong"},headers=ORIGIN_HEADERS)
        self.assertEqual(r.status_code,401)
        self.assertNotIn("wrong",r.text)
        for i in range(6):
            self.assertTrue(self.app.state.owner_sessions.admit_login())
        self.assertEqual(self.login().status_code,429)

    def test_session_expiry_and_bound(self):
        clock=[1000.]
        s=OwnerSessions(VERIFIER,clock=lambda:clock[0])
        a,k=s.authenticate(PASSWORD)
        self.assertEqual(s.lookup(a),k)
        clock[0]+=1800
        self.assertIsNone(s.lookup(a))
        a,k=s.authenticate(PASSWORD)
        for _ in range(4):
            clock[0]+=1
            s.authenticate(PASSWORD)
        self.assertIsNone(s.lookup(a))
        self.assertEqual(len(s.sessions),4)
        # Only random token hashes, not original cookies/passwords, retained.
        self.assertTrue(all(isinstance(x,bytes) and len(x)==32 for x in s.sessions))

    def test_recent_active_tabs_suppressed_and_no_identifiers(self):
        from app import privacy_metrics
        def report(active):
            conn=sqlite3.connect(":memory:")
            now=int(time.time())
            conn.execute("CREATE TABLE active_session(token_hash BLOB,seen INTEGER,active INTEGER)")
            conn.execute("CREATE TABLE session_totals(hour INTEGER,sessions INTEGER,active_seconds INTEGER)")
            conn.execute("CREATE TABLE activity(hour INTEGER,event TEXT,bucket TEXT,n INTEGER)")
            conn.executemany("INSERT INTO active_session VALUES(?,?,?)",
                             [(f"fixture-{i}",now-60,1) for i in range(active)]+[("old",now-100,1),("inactive",now,0)])
            conn.execute("INSERT INTO session_totals VALUES(?,?,?)",(now//3600,12,480))
            with patch.object(privacy_metrics,"analytics_path",return_value=Path("/unused")):
                with patch.object(privacy_metrics,"connect",return_value=conn):
                    return privacy_metrics.summary(24)
        self.assertIsNone(report(4)["recently_active_sessions"])
        sample=report(5)
        self.assertEqual(sample["recently_active_sessions"],5)
        self.assertNotIn("fixture-",str(sample))

    def test_configuration_fails_closed_off_staging(self):
        text="pbkdf2-sha256:600000:"+SALT.hex()+":"+VERIFIER[1].hex()
        with patch.dict(os.environ,{"HELPMAP_OWNER_DASHBOARD_PASSWORD_HASH":text,"HELPMAP_OWNER_DASHBOARD_STAGE_ONLY":"staging"}):
            self.assertFalse(OwnerSessions.configured().enabled)
            with patch.object(db,"DB_PATH",Path("/srv/helpmap-staging/data/data.db")):
                self.assertTrue(OwnerSessions.configured().enabled)
                with patch.dict(os.environ,{"HELPMAP_OWNER_DASHBOARD_PASSWORD_HASH":"invalid"}):
                    self.assertFalse(OwnerSessions.configured().enabled)


if __name__ == "__main__":
    unittest.main()
