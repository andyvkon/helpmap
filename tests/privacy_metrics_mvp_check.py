"""Offline tests; synthetic ASGI clients + isolated private SQLite stores only."""
import os,sys,tempfile,time,types,unittest,sqlite3,statistics
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ["ADMIN_TOKEN"]="a"*40  # isolated standalone test process only
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import security
# No access to project resource database or production environment.
fake_db=types.ModuleType("app.db");fake_db.DB_PATH=Path("/srv/helpmap-staging/data/data.db")
sys.modules["app.db"]=fake_db
from app import privacy_metrics as v,security_enforcement as s
from pydantic import ValidationError
ORIGIN={"Origin":v.STAGE_ORIGIN,"Sec-Fetch-Site":"same-origin"}
OWNER={"X-Admin-Token":"a"*40}
SCOPED={"X-HelpMap-Scoped-Token":"b"*40}
class TestPrivacy(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        path=Path(self.temp.name);path.chmod(0o700)
        self.env=patch.dict(os.environ,{"HELPMAP_PRIVACY_STAGE_ONLY":"staging","HELPMAP_VISIT_METRICS_DB":str(path/"privacy-metrics.sqlite3"),"HELPMAP_SECURITY_DB":str(path/"security-events.sqlite3"),"HELPMAP_SECURITY_TRUSTED_SCOPE":"owner-verified","HELPMAP_SECURITY_OWNER_IPS":"8.8.8.8","HELPMAP_CONTROL_CENTER_TOKEN":"b"*40})
        self.env.start();self.addCleanup(self.env.stop);self.addCleanup(self.temp.cleanup)
        v._gate_tokens=10000;v._gate_last=time.monotonic()
        self.assertTrue(v.initialize());self.assertTrue(s.initialize())
        self.app=FastAPI();security.configure_scoped_credentials(self.app)
        self.app.include_router(v.router);self.app.include_router(s.router)
        self.app.add_middleware(security.AdminCredentialHeaderGuard)
        self.app.add_middleware(s.SecurityControlMiddleware)
        @self.app.get("/api/v2/resources/nearby")
        def near():return {"ok":True}
        @self.app.get("/api/v2/admin/health")
        def health():return {"ok":True}
        self.c=TestClient(self.app,client=("1.1.1.1",4000))
    def test_disabled_without_stage(self):
        with patch.dict(os.environ,{"HELPMAP_PRIVACY_STAGE_ONLY":""}):
            self.assertIsNone(v.analytics_path());self.assertIsNone(s.security_path())
            self.assertFalse(self.c.get("/api/v2/visit-metrics/config").json()["enabled"])
    def test_origin_and_strict_pii_rejection(self):
        endpoint="/api/v2/visit-metrics/batch"
        payload={"counts":[{"event":"page_view","bucket":"map","count":1}]}
        self.assertEqual(self.c.post(endpoint,json=payload).status_code,403)
        for extra in {"ip":"8.8.8.8","zip":"60074","search":"secret","token":"a"*32}:
            self.assertEqual(self.c.post(endpoint,headers=ORIGIN,json={**payload,extra:"secret"}).status_code,422)
        self.assertEqual(self.c.post(endpoint,headers=ORIGIN,json={"counts":[{"event":"page_view","bucket":"resource/123","count":1}]}).status_code,422)
        self.assertEqual(self.c.post(endpoint,headers=ORIGIN,content=b"x"*2049).status_code,415)
        self.assertEqual(self.c.post(endpoint,headers={**ORIGIN,"Content-Type":"application/json"},content=b"x"*2049).status_code,413)
    def test_session_hash_no_joint_activity_expiry_and_replay(self):
        now=int(time.time());t="12"*16
        msg=v.Heartbeat(token=t,active=True)
        v.pulse(msg,now);v.pulse(msg,now+1);v.pulse(msg,now+60)
        with closing(v.connect(v.analytics_path(),v.APP_ID)) as c:
            self.assertEqual(c.execute("SELECT sum(sessions),sum(active_seconds) FROM session_totals").fetchone(),(1,60))
            self.assertNotIn(t.encode(),v.analytics_path().read_bytes())
            self.assertEqual(len(c.execute("SELECT token_hash FROM active_session").fetchone()[0]),32)
            for table in ("active_session","activity","session_totals"):
                columns={a[1] for a in c.execute("PRAGMA table_info("+table+")")}
                self.assertFalse(columns&{"ip","url","zip","query","body","resource_id","user_id","session_id","user_agent"})
            self.assertNotIn("token_hash",{a[1] for a in c.execute("PRAGMA table_info(activity)")})
        v.pulse(msg,now+1900)
        with closing(v.connect(v.analytics_path(),v.APP_ID)) as c:self.assertEqual(c.execute("SELECT sum(sessions) FROM session_totals").fetchone()[0],2)
    def test_bounded_schema_and_suppression(self):
        b=v.Batch(counts=[{"event":"page_view","bucket":"map","count":4}]);v.ingest(b)
        self.assertEqual(v.summary(24)["page_action_device"],[])
        v.ingest(b);self.assertEqual(v.summary(24)["page_action_device"][0]["count"],8)
        with self.assertRaises(ValidationError):v.Batch(counts=[{"event":"page_view","bucket":"map","count":1}]*2)
        with self.assertRaises(ValidationError):v.Heartbeat(token="a"*32,active=True,ip="x")
    def test_auth_scope_and_admin_no_csrf(self):
        self.assertEqual(self.c.get("/api/v2/control-center/visit-metrics").status_code,401)
        self.assertEqual(self.c.get("/api/v2/control-center/visit-metrics",headers=SCOPED).status_code,200)
        self.assertEqual(self.c.get("/api/v2/admin/security-events",headers=SCOPED).status_code,401)
        self.assertEqual(self.c.get("/api/v2/admin/security-events",headers=OWNER).status_code,200)
        data={"ip":"9.9.9.9","minutes":10,"reason":"abuse"}
        self.assertEqual(self.c.post("/api/v2/admin/security-events/block",headers=OWNER,json=data).status_code,403)
        for ip in ("1.1.1.1","8.8.8.8","127.0.0.1","10.1.1.1"):
            self.assertEqual(self.c.post("/api/v2/admin/security-events/block",headers={**OWNER,**ORIGIN},json={**data,"ip":ip}).status_code,400)
    def test_block_unblock_expire_and_forged_proxy(self):
        self.assertEqual(self.c.post("/api/v2/admin/security-events/block",headers={**OWNER,**ORIGIN},json={"ip":"9.9.9.9","minutes":10,"reason":"abuse"}).status_code,200)
        blocked=TestClient(self.app,client=("9.9.9.9",4001))
        self.assertEqual(blocked.get("/api/v2/resources/nearby",headers={"X-Forwarded-For":"8.8.8.8"}).status_code,429)
        self.assertEqual(blocked.get("/api/v2/admin/health").status_code,200)
        self.assertEqual(self.c.get("/api/v2/resources/nearby",headers={"X-Forwarded-For":"9.9.9.9"}).status_code,200)
        self.assertEqual(self.c.post("/api/v2/admin/security-events/unblock",headers={**OWNER,**ORIGIN},json={"ip":"9.9.9.9"}).status_code,200)
        self.assertEqual(s.read_blocks(),{})
        with closing(s.connect(s.security_path(),s.APP_ID)) as c:
            self.assertTrue(c.execute("SELECT 1 FROM incidents WHERE kind='owner_unblock'").fetchone())
            c.execute("INSERT INTO blocks VALUES(?,?,?)",("9.9.9.9",int(time.time())-1,"abuse"));c.commit()
        self.assertEqual(s.read_blocks(),{})
    def test_private_paths_and_wrong_db(self):
        with patch.dict(os.environ,{"HELPMAP_SECURITY_DB":str(v.analytics_path())}):self.assertIsNone(s.security_path())
        path=v.analytics_path();path.chmod(0o644);self.assertIsNone(v.analytics_path());path.chmod(0o600)
        with self.assertRaises(OSError):v.connect(path,s.APP_ID)
    def test_failed_db_is_nonfatal(self):
        path=v.analytics_path();path.chmod(0o644)
        v.pulse(v.Heartbeat(token="1"*32,active=True));v.ingest(v.Batch(counts=[{"event":"page_view","bucket":"map","count":1}]))
        path.chmod(0o600)
        self.assertEqual(self.c.get("/api/v2/resources/nearby").status_code,200)
    def test_retention(self):
        old=int(time.time())-91*86400
        v.pulse(v.Heartbeat(token="2"*32,active=True),old);v.ingest(v.Batch(counts=[{"event":"page_view","bucket":"map","count":8}]),old)
        v.initialize()
        with closing(v.connect(v.analytics_path(),v.APP_ID)) as c:
            for table in ("active_session","activity","session_totals"):self.assertEqual(c.execute("SELECT count(*) FROM "+table).fetchone()[0],0)
    def test_valid_http_ingest_and_duplicate_auth(self):
        self.assertEqual(self.c.post("/api/v2/visit-metrics/pulse",headers=ORIGIN,json={"token":"ab"*16,"active":True}).status_code,204)
        self.assertEqual(self.c.post("/api/v2/visit-metrics/batch",headers=ORIGIN,json={"counts":[{"event":"page_view","bucket":"map","count":5}]}).status_code,204)
        self.assertEqual(v.summary(24)["page_action_device"][0]["count"],5)
        self.assertEqual(self.c.get("/api/v2/admin/security-events",headers={**OWNER,**SCOPED}).status_code,401)
    def test_busy_analytics_does_not_block_map(self):
        with closing(v.connect(v.analytics_path(),v.APP_ID)) as c:
            c.execute("BEGIN IMMEDIATE")
            start=time.perf_counter()
            v.ingest(v.Batch(counts=[{"event":"page_view","bucket":"map","count":1}]))
            self.assertLess(time.perf_counter()-start,.5)
            c.rollback()
        self.assertEqual(self.c.get("/api/v2/resources/nearby").status_code,200)
    def test_origin_does_not_drain_admission(self):
        from fastapi import HTTPException
        endpoint="/api/v2/visit-metrics/batch"
        payload={"counts":[{"event":"page_view","bucket":"map","count":1}]}
        with patch.object(v,"_gate_tokens",-1000),patch.object(v,"_gate_last",time.monotonic()):
            self.assertEqual(self.c.post(endpoint,json=payload).status_code,403)
            self.assertEqual(self.c.post(endpoint,headers={**ORIGIN,"Content-Type":"text/plain"},content="x").status_code,415)
            self.assertEqual(self.c.post(endpoint,headers=ORIGIN,json=payload).status_code,429)
    def test_protected_self_unblock_remains_possible(self):
        now=int(time.time())
        with closing(s.connect(s.security_path(),s.APP_ID)) as c:
            for ip in ("1.1.1.1","8.8.8.8"):
                c.execute("INSERT INTO blocks VALUES(?,?,?)",(ip,now+60,"operator_review"))
            c.commit()
        for ip in ("1.1.1.1","8.8.8.8"):
            self.assertEqual(self.c.post("/api/v2/admin/security-events/unblock",headers={**OWNER,**ORIGIN},json={"ip":ip}).status_code,200)
            self.assertEqual(self.c.post("/api/v2/admin/security-events/block",headers={**OWNER,**ORIGIN},json={"ip":ip,"minutes":10,"reason":"abuse"}).status_code,400)
        self.assertEqual(s.read_blocks(),{})
    def test_sidecars_and_sqlite_deletion_maintenance(self):
        path=v.analytics_path()
        side=Path(str(path)+"-wal")
        self.assertFalse(side.exists())
        side.symlink_to(path.parent/"nonexistent")
        self.assertIsNone(v.analytics_path());side.unlink()
        with closing(v.connect(path,v.APP_ID)) as c:
            self.assertEqual(c.execute("PRAGMA secure_delete").fetchone()[0],1)
            self.assertEqual(c.execute("PRAGMA journal_size_limit").fetchone()[0],0)
        self.assertTrue(v.initialize());self.assertTrue(s.initialize())
    def test_flag_off_never_creates_private_store(self):
        temp=Path(self.temp.name)/"off";temp.mkdir(mode=0o700)
        with patch.dict(os.environ,{"HELPMAP_PRIVACY_STAGE_ONLY":"","HELPMAP_VISIT_METRICS_DB":str(temp/"privacy-metrics.sqlite3"),"HELPMAP_SECURITY_DB":str(temp/"security-events.sqlite3")}):
            self.assertFalse(v.initialize());self.assertFalse(s.initialize())
            self.assertEqual(list(temp.iterdir()),[])
        with patch.dict(os.environ,{"HELPMAP_SECURITY_TRUSTED_SCOPE":""}): self.assertIsNone(s.security_path())
        with patch.dict(os.environ,{"HELPMAP_SECURITY_OWNER_IPS":"127.0.0.1"}): self.assertIsNone(s.security_path())
    def test_wal_and_admission(self):
        with closing(v.connect(v.analytics_path(),v.APP_ID)) as c:self.assertEqual(c.execute("PRAGMA journal_mode").fetchone()[0],"wal")
        with patch.object(v,"_gate_tokens",-1000),patch.object(v,"_gate_last",time.monotonic()):
            from fastapi import HTTPException
            with self.assertRaises(HTTPException):v.admit()

if __name__=="__main__":unittest.main(verbosity=2)
