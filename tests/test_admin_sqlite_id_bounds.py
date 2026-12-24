"""Boundary validation on isolated synthetic data; no live admin actions."""
import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
os.environ.setdefault("ADMIN_TOKEN","synthetic-id-bounds-only")
from fastapi.testclient import TestClient
from app import db
from app.security import ADMIN_TOKEN
from main import create_app
ORIGIN={"Origin":"https://staging.myhelpmap.com","Sec-Fetch-Site":"same-origin"}
ADMIN={**ORIGIN,"X-Admin-Token":ADMIN_TOKEN}
MAX=2**63-1
class AdminIdBounds(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        p=patch.object(db,"DB_PATH",Path(t.name)/"test.sqlite");p.start();self.addCleanup(p.stop)
        self.client=TestClient(create_app(),raise_server_exceptions=False);self.addCleanup(self.client.close)
    def test_invalid_identifiers_auth_and_response(self):
        for value in (0,-1,MAX+1,10**30):
            for method,url,body in [
                ("GET",f"/api/v2/admin/outcomes?before={value}",None),
                ("PATCH",f"/api/v2/admin/outcomes/{value}",{"state":"rejected"}),
                ("PATCH",f"/api/v2/grants/{value}/publish",None),
                ("PATCH",f"/api/v2/grants/{value}/unpublish",None)]:
                with self.subTest(method=method,url=url):
                    self.assertEqual(self.client.request(method,url,headers=ADMIN,json=body).status_code,422)
                    self.assertEqual(self.client.request(method,url,headers=ORIGIN,json=body).status_code,401)
        self.assertEqual(self.client.get(f"/api/v2/admin/outcomes?before={MAX}",headers=ADMIN).status_code,200)
        self.assertEqual(self.client.patch(f"/api/v2/admin/outcomes/{MAX}",headers=ADMIN,json={"state":"rejected"}).status_code,404)
        for action in ("publish","unpublish"):
            self.assertEqual(self.client.patch(f"/api/v2/grants/{MAX}/{action}",headers=ADMIN).status_code,200)
    def test_public_state_coverage_offset_boundary(self):
        with db.get_conn() as conn:
            conn.execute("INSERT INTO grants(title,address,category,state,status,lat,lng) VALUES ('Synthetic fixture','Synthetic address','jobs','IL','published',42,-88)")
            conn.commit()
        for cost in ("false","true"):
            for invalid in (-1,MAX+1,10**30):
                response=self.client.get("/api/v2/resources/state-coverage",params={"state":"IL","offset":invalid,"include_cost_counts":cost})
                self.assertEqual(response.status_code,422)
            response=self.client.get("/api/v2/resources/state-coverage",params={"state":"IL","offset":MAX,"include_cost_counts":cost})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()["resources"],[])
            self.assertEqual(response.json()["total"],1)
            response=self.client.get("/api/v2/resources/state-coverage",params={"state":"IL","offset":0,"include_cost_counts":cost})
            self.assertEqual(response.status_code,200)
            self.assertEqual(len(response.json()["resources"]),1)

    def test_manual_entry_validation_before_write(self):
        url="/api/v2/grants/"
        valid={"title":"Synthetic fixture","summary":"Synthetic description","category":"jobs","lat":42,"lng":-88}
        invalid=[{"lat":1000},{"lat":"not-number"},{"lng":1800},{"lat":[]},{"lat":False},
                 {"lat":"NaN"},{"lat":"Infinity"},{"lat":0,"lng":0},{"title":""},{"title":[]},
                 {"summary":{}},{"category":"invalid"},{"category":[]},{"status":"invalid"},{"status":[]},
                 {"working_hours":{}},{"url":"javascript:alert(1)"},{"url":"https://user:pass@example.test/"},{"url":"https://example.test:bad/"},
                 {"url":"https://example test/"},{"url":"https://example.test/invalid\npath"},
                 {"address":[]}]
        for change in invalid:
            with self.subTest(change=change):
                self.assertEqual(self.client.post(url,headers=ADMIN,json={**valid,**change}).status_code,422)
                self.assertEqual(self.client.post(url,headers=ORIGIN,json={**valid,**change}).status_code,401)
        self.assertEqual(self.client.post(url,headers=ADMIN,json={"title":"Incomplete"}).status_code,400)
        with db.get_conn() as conn:self.assertEqual(conn.execute("SELECT COUNT(*) FROM grants").fetchone()[0],0)
        response=self.client.post(url,headers=ADMIN,json={**valid,"lat":"42","category":"employment","url":"https://example.test"})
        self.assertEqual(response.status_code,200)
        gid=response.json()["id"]
        with db.get_conn() as conn:
            self.assertEqual(tuple(conn.execute("SELECT status,category,lat,lng FROM grants WHERE id=?",(gid,)).fetchone()),("draft","jobs",42.0,-88.0))

    def test_valid_existing_behavior_and_scope(self):
        with db.get_conn() as conn:
            gid=conn.execute("INSERT INTO grants(title,address,category,status,lat,lng) VALUES ('Synthetic fixture','Synthetic address','jobs','draft',42,-88)").lastrowid
            conn.commit()
        for action,status in (("publish","published"),("unpublish","draft")):
            self.assertEqual(self.client.patch(f"/api/v2/grants/{gid}/{action}",headers=ADMIN).status_code,200)
            with db.get_conn() as conn:self.assertEqual(conn.execute("SELECT status FROM grants WHERE id=?",(gid,)).fetchone()[0],status)
        payload={"submission_id":str(uuid4()),"consent":True,"found_training":True}
        self.assertEqual(self.client.post("/api/v2/outcomes",headers=ORIGIN,json=payload).status_code,201)
        oid=self.client.get("/api/v2/admin/outcomes",headers=ADMIN).json()["items"][0]["id"]
        self.assertEqual(self.client.patch(f"/api/v2/admin/outcomes/{oid}",headers=ADMIN,json={"state":"approved"}).status_code,200)
        self.assertEqual(self.client.get("/api/v2/admin/outcomes?state=approved",headers=ADMIN).json()["items"][0]["id"],oid)
        self.assertEqual(self.client.get("/api/v2/outcomes/summary").json()["counts"]["found_training"],None)
if __name__=="__main__":unittest.main()
